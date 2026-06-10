"""The provenance store and re-gating sweep - the spine the P-layers stand on.

P1 gates a record at ingestion, but rights change afterwards (a source revoked,
consent withdrawn, a license expired). A one-shot gate cannot honour that; the
spine that can is a *persistent store of identified records* plus a *re-gating
sweep* that re-runs the (pure) gate against the current registry and reports
what flipped.

Two mechanisms:
  - **Re-gating**: re-evaluate every stored block against the live registry. A
    record that was admitted and whose source is now revoked flips PASS ->
    BLOCKED - that is revocation propagation, not a fresh ingestion.
  - **Taint propagation**: a record derived from a now-revoked record is itself
    revoked, walked transitively along `derived_from`. This is
    most-restrictive-wins at the data layer - a derivative cannot be cleaner
    than its inputs.

The store is keyed by `record_id` precisely so a later rights event (or a
sweep) can find the exact record again; without that identity neither
re-gating nor P3 back-tracing is possible.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .p1_provenance import (
    Verdict,
    RefStatus,
    ProvenanceResult,
    gate_provenance,
    default_verify_signature,
    default_resolve_ref,
)


@dataclass
class StoredRecord:
    record_id: str
    block: dict
    verdict: Verdict
    ever_admitted: bool = False  # was PASS at least once (survives a later re-gate)


class ProvenanceStore:
    """A persistent set of provenance records, keyed by record_id."""

    def __init__(self) -> None:
        self._records: dict[str, StoredRecord] = {}

    def add(self, block: dict, result: ProvenanceResult) -> None:
        """Store a record's provenance block and its current verdict."""
        rid = result.record_id or (block.get("record_id") if isinstance(block, dict) else None)
        if not isinstance(rid, str) or not rid:
            raise ValueError("cannot store a record without a string record_id")
        existing = self._records.get(rid)
        ever = result.verdict is Verdict.PASS or bool(existing and existing.ever_admitted)
        self._records[rid] = StoredRecord(rid, dict(block), result.verdict, ever)

    def get(self, record_id: str) -> StoredRecord | None:
        return self._records.get(record_id)

    def all(self) -> list[StoredRecord]:
        return list(self._records.values())

    def dependents(self, record_id: str) -> list[str]:
        """record_ids whose `derived_from` lists `record_id` (forward lineage)."""
        return [
            r.record_id
            for r in self._records.values()
            if record_id in (r.block.get("derived_from") or [])
        ]

    def _set_verdict(self, record_id: str, verdict: Verdict) -> None:
        self._records[record_id].verdict = verdict

    def __len__(self) -> int:
        return len(self._records)

    def __contains__(self, record_id: object) -> bool:
        return record_id in self._records

    # --- persistence ------------------------------------------------------

    def save(self, path: str | Path) -> None:
        data = {
            rid: {
                "block": rec.block,
                "verdict": rec.verdict.value,
                "ever_admitted": rec.ever_admitted,
            }
            for rid, rec in self._records.items()
        }
        Path(path).write_text(json.dumps(data, indent=2, sort_keys=True))

    @classmethod
    def load(cls, path: str | Path) -> "ProvenanceStore":
        store = cls()
        data = json.loads(Path(path).read_text()) if Path(path).exists() else {}
        for rid, rec in data.items():
            store._records[rid] = StoredRecord(
                rid, rec["block"], Verdict(rec["verdict"]), rec.get("ever_admitted", False)
            )
        return store


@dataclass
class SweepChange:
    record_id: str
    old: Verdict
    new: Verdict
    reason: str  # "re-gated" or "tainted by <ancestor record_id>"


@dataclass
class SweepReport:
    changes: list[SweepChange] = field(default_factory=list)

    @property
    def revoked(self) -> list[SweepChange]:
        """Records that were admitted and no longer are - the actionable set."""
        return [c for c in self.changes if c.old is Verdict.PASS and c.new is not Verdict.PASS]

    @property
    def headline(self) -> str:
        if not self.changes:
            return "re-gate: no change"
        return f"re-gate: {len(self.changes)} changed, {len(self.revoked)} revoked"


def resweep(
    store: ProvenanceStore,
    registry: dict[str, dict],
    verify_signature: Callable[[dict, dict], "bool | None"] = default_verify_signature,
    resolve_ref: Callable[[str], RefStatus] = default_resolve_ref,
    propagate_taint: bool = True,
) -> SweepReport:
    """Re-gate every stored record against the current registry and rights.

    Returns the *net* verdict change per record since it was last evaluated. A
    source revoked in `registry`, or an authorization/consent revoked or expired
    per `resolve_ref`, flips its records PASS -> BLOCKED; with `propagate_taint`,
    any record whose lineage (`derived_from`) includes a currently-non-PASS
    record is itself BLOCKED.

    Taint is computed from the *current* verdict state, not just this sweep's
    deltas, so it is idempotent: a derivative whose ancestor stays blocked stays
    tainted on every subsequent sweep instead of silently re-admitting itself.
    The store is updated in place.
    """
    old = {rec.record_id: rec.verdict for rec in store.all()}

    # 1. Re-gate each record against its own provenance (own-validity verdict).
    for rec in store.all():
        store._set_verdict(rec.record_id, gate_provenance(rec.block, registry, verify_signature, resolve_ref).verdict)

    # 2. Taint to a fixpoint over the current state: a derivative cannot be
    #    cleaner than any of its (transitive) inputs.
    taint_reason: dict[str, str] = {}
    if propagate_taint:
        changed = True
        while changed:
            changed = False
            for rec in store.all():
                if rec.verdict is not Verdict.PASS:
                    continue
                bad_parent = next(
                    (
                        p
                        for p in (rec.block.get("derived_from") or [])
                        if (store.get(p) is not None and store.get(p).verdict is not Verdict.PASS)
                    ),
                    None,
                )
                if bad_parent is not None:
                    store._set_verdict(rec.record_id, Verdict.BLOCKED)
                    taint_reason[rec.record_id] = f"tainted by {bad_parent}"
                    changed = True

    # 3. Record only net changes (old -> new), with the right reason.
    changes = [
        SweepChange(rec.record_id, old[rec.record_id], rec.verdict, taint_reason.get(rec.record_id, "re-gated"))
        for rec in store.all()
        if rec.verdict is not old[rec.record_id]
    ]
    return SweepReport(changes)
