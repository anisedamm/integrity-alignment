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

from .p1_provenance import Verdict
from .provenance_store import ProvenanceStore

DEFAULT_MAX_EVENT_RATE = 0.1  # proxy: surfaced-event rate above this is drift
DEFAULT_MIN_HISTORY = 20      # too few admitted records to judge a source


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

    @property
    def headline(self) -> str:
        base = (
            f"rights audit (lower-bound): {len(self.alarms)} source(s) drifting, "
            f"{len(self.unaudited)} too sparse to judge"
        )
        if self.alarms:
            return base + f": {[a.subject for a in self.alarms]}"
        return base


def audit_rights(
    store: ProvenanceStore,
    events: list[RightsEvent],
    max_event_rate: float = DEFAULT_MAX_EVENT_RATE,
    min_history: int = DEFAULT_MIN_HISTORY,
) -> RightsAuditReport:
    """Audit each trusted source against the rights events on its admitted records.

    Only PASS (admitted) records are in scope - a record we already blocked is
    not evidence about the proxy. A record counts as having a rights event when
    an event names it directly, or names its whole source. A source with too few
    admitted records is reported `unaudited` (a coverage gap, not a pass).
    """
    by_source: dict[str, list[str]] = {}
    for rec in store.all():
        if rec.verdict is Verdict.PASS:
            sid = rec.block.get("source_id")
            by_source.setdefault(sid, []).append(rec.record_id)

    event_record_ids = {e.record_id for e in events if e.record_id}
    event_source_ids = {e.source_id for e in events if e.source_id}

    report = RightsAuditReport()
    for sid, rids in sorted(by_source.items()):
        if len(rids) < min_history:
            report.unaudited.append(sid)
            continue
        report.audited.append(sid)
        flagged = sum(1 for r in rids if r in event_record_ids or sid in event_source_ids)
        rate = flagged / len(rids)
        if rate > max_event_rate:
            report.alarms.append(
                RightsAlarm(sid, len(rids), flagged, round(rate, 3), max_event_rate)
            )
    return report
