"""P3 - Rights-Alignment Audit: the R2/R3 analogue of L3.

Like L3, P3 treats a green signal as a proxy and watches its gap to the real
objective - here, the human value of holding the rights to the data. "We admit
records from source X" (P1 PASS) is a proxy for "we actually hold the right to
use them"; P3 back-tests that proxy against the rights events that later surface
(takedowns, complaints, revocations) and alarms when an admitted source keeps
generating them - the proxy has drifted from the value it stands for.

It is **out-of-band**, not a per-batch stage: it runs on the persistent
provenance store + an accruing rights-events log, on a schedule. And it is
**lower-bound only** - you observe just the violations that surfaced, so a quiet
audit is weak evidence of compliance, never proof. The threshold here is a proxy
that should itself be registered and calibrated (kept a parameter for now).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from .provenance_config import ProvenanceAuditConfig
from .provenance_store import ProvenanceStore

# Registered values live in provenance_audit_config; these are only the fallback.
DEFAULT_MAX_EVENT_RATE = ProvenanceAuditConfig().max_event_rate
DEFAULT_MIN_HISTORY = ProvenanceAuditConfig().min_history

# Severity weights by event kind: an upheld takedown/revocation is full weight;
# an unproven complaint/dispute counts less. An unknown kind takes the moderate
# default rather than being ignored.
DEFAULT_KIND_WEIGHTS = {
    "takedown": 1.0,
    "revocation": 1.0,
    "dispute": 0.5,
    "complaint": 0.3,
}
DEFAULT_KIND_WEIGHT = 0.5


@dataclass
class RightsEvent:
    """A surfaced rights problem, joined back to a record or a whole source."""

    kind: str  # takedown | complaint | revocation | dispute
    date: str
    record_id: str | None = None
    source_id: str | None = None


@dataclass
class RightsAlarm:
    subject: str  # the source whose trust proxy is drifting
    admitted: int
    events: int
    event_rate: float
    threshold: float
    verdict: str = "trusted source generating rights events above tolerance - re-review or retire"


@dataclass
class RightsAuditReport:
    alarms: list[RightsAlarm] = field(default_factory=list)
    audited: list[str] = field(default_factory=list)
    unaudited: list[str] = field(default_factory=list)
    unattributable_events: int = 0  # surfaced but join-able to no record/source

    @property
    def headline(self) -> str:
        base = (
            f"rights audit (lower-bound): {len(self.alarms)} source(s) drifting, "
            f"{len(self.unaudited)} too sparse to judge"
        )
        if self.unattributable_events:
            base += f", {self.unattributable_events} unattributable event(s)"
        if self.alarms:
            return base + f": {[a.subject for a in self.alarms]}"
        return base


def _parse_date(value: str) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _with_dependents(store: ProvenanceStore, record_id: str) -> set[str]:
    """A record id plus all its transitive derivatives (forward lineage)."""
    seen = {record_id}
    frontier = [record_id]
    while frontier:
        for dep in store.dependents(frontier.pop()):
            if dep not in seen:
                seen.add(dep)
                frontier.append(dep)
    return seen


def _in_window(events: list[RightsEvent], window_days: int | None, as_of: date | None):
    if not window_days:
        return events
    end = as_of or date.today()
    start = end - timedelta(days=window_days)
    kept = []
    for e in events:
        d = _parse_date(e.date)
        if d is None or start <= d <= end:  # unparseable -> keep (conservative)
            kept.append(e)
    return kept


def audit_rights(
    store: ProvenanceStore,
    events: list[RightsEvent],
    max_event_rate: float | None = None,
    min_history: int | None = None,
    window_days: int | None = None,
    as_of: date | None = None,
    config: ProvenanceAuditConfig | None = None,
    kind_weights: dict[str, float] | None = None,
) -> RightsAuditReport:
    """Audit each trusted source against the rights events on its records.

    Scope is records that were *ever admitted* (PASS at least once) - including
    ones a rights event later flipped to BLOCKED, since that event is the
    strongest evidence, not a reason to drop it.

    A record's event weight is the strongest event touching it, where "touching"
    means: an event names it directly, names a record it is *derived from*
    (lineage back-tracing - a derivative cannot be cleaner than a struck-down
    input), or names its whole source. Events are weighted by `kind` (a takedown
    counts more than a complaint) so a high-noise source and an all-upheld source
    are not treated alike; the source's rate is the mean weight over its records.

    A source with too few records is reported `unaudited` (coverage gap, not a
    pass); events naming neither a record nor a source are counted as
    `unattributable`. With `window_days`, only events in the trailing window
    (ending `as_of`/today) count, so a source can recover.
    """
    cfg = config or ProvenanceAuditConfig()
    max_event_rate = cfg.max_event_rate if max_event_rate is None else max_event_rate
    min_history = cfg.min_history if min_history is None else min_history
    weights = {**DEFAULT_KIND_WEIGHTS, **(kind_weights or {})}

    windowed = _in_window(events, window_days, as_of)

    by_source: dict[str, list[str]] = {}
    for rec in store.all():
        if rec.ever_admitted:
            sid = rec.block.get("source_id") or "<unknown>"
            by_source.setdefault(sid, []).append(rec.record_id)

    # Per-record / per-source event weight, propagating record events down the
    # lineage (a struck record implicates its transitive derivatives).
    record_weight: dict[str, float] = {}
    source_weight: dict[str, float] = {}
    unattributable = 0
    for e in windowed:
        w = weights.get(e.kind, DEFAULT_KIND_WEIGHT)
        if e.record_id:
            for rid in _with_dependents(store, e.record_id):
                record_weight[rid] = max(record_weight.get(rid, 0.0), w)
        if e.source_id:
            source_weight[e.source_id] = max(source_weight.get(e.source_id, 0.0), w)
        if not e.record_id and not e.source_id:
            unattributable += 1

    report = RightsAuditReport(unattributable_events=unattributable)
    for sid, rids in sorted(by_source.items()):
        if len(rids) < min_history:
            report.unaudited.append(sid)
            continue
        report.audited.append(sid)
        per_record = [max(record_weight.get(r, 0.0), source_weight.get(sid, 0.0)) for r in rids]
        flagged = sum(1 for w in per_record if w > 0)
        rate = sum(per_record) / len(rids)
        if rate > max_event_rate:
            report.alarms.append(
                RightsAlarm(sid, len(rids), flagged, round(rate, 3), max_event_rate)
            )
    return report
