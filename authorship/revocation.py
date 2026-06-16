"""Revocation: retract a record, and propagate the taint down its lineage.

The ledger is append-only, so nothing is ever edited away - a **retraction** is
itself a new, chained, attributable record pointing at its target (`kind =
"retraction"`, `parents = [target_id]`). That keeps the audit honest: you can
prove *who* retracted *what* and *when*, and the retraction cannot be silently
removed any more than the original could.

`resweep` then answers the integrity-over-time question: given the retractions on
record, what is no longer trustworthy? A directly-retracted record is **retracted**;
anything transitively derived from a retracted record is **tainted** - a
derivative cannot be cleaner than an ancestor that was withdrawn. This mirrors the
data pipeline's re-gating sweep: the same record, re-judged against current state,
not re-ingested.
"""

from __future__ import annotations

from dataclasses import dataclass

from .ledger import CONTRADICTION_KIND, Ledger, NON_WORK_KINDS, RETRACTION_KIND


@dataclass
class ResweepReport:
    retracted: list[str]        # ids with a retraction record against them
    tainted: list[str]          # ids transitively derived from a retracted id

    @property
    def affected(self) -> set[str]:
        return set(self.retracted) | set(self.tainted)

    @property
    def clean(self) -> bool:
        return not self.retracted and not self.tainted

    def status(self, record_id: str) -> str:
        if record_id in self.retracted:
            return "retracted"
        if record_id in self.tainted:
            return "tainted"
        return "active"

    @property
    def summary(self) -> str:
        if self.clean:
            return "all records active - no retractions on file"
        return (
            f"{len(self.retracted)} retracted {self.retracted}; "
            f"{len(self.tainted)} tainted by lineage {self.tainted}"
        )


def retracted_ids(ledger: Ledger) -> set[str]:
    """Targets named by any retraction record."""
    out: set[str] = set()
    for r in ledger.records:
        if r.kind == RETRACTION_KIND:
            out.update(r.parents)
    return out


def disputed_ids(ledger: Ledger) -> set[str]:
    """Pieces contested by an active declared contradiction.

    A contradiction record names two pieces that conflict. While both still exist
    and neither is retracted, the dispute is active: both are contested - not
    definitively held - until a human resolves the fork (by retracting one, or by
    retracting the contradiction record itself).
    """
    works = {r.id for r in ledger.records if r.kind not in NON_WORK_KINDS}
    retracted = retracted_ids(ledger)
    out: set[str] = set()
    for r in ledger.records:
        if r.kind == CONTRADICTION_KIND and len(r.parents) >= 2:
            a, b = r.parents[0], r.parents[1]
            if a in works and b in works and a not in retracted and b not in retracted:
                out.update((a, b))
    return out


def resweep(ledger: Ledger) -> ResweepReport:
    """Re-judge every record against the retractions currently on file."""
    retracted = retracted_ids(ledger)
    # Lineage of substantive records (retraction records are not themselves works).
    parents_of = {
        r.id: list(r.parents)
        for r in ledger.records
        if r.kind not in NON_WORK_KINDS
    }

    def derives_from_retracted(rid: str, seen: set[str]) -> bool:
        for p in parents_of.get(rid, []):
            if p in retracted:
                return True
            if p not in seen:
                seen.add(p)
                if derives_from_retracted(p, seen):
                    return True
        return False

    tainted = {
        rid
        for rid in parents_of
        if rid not in retracted and derives_from_retracted(rid, set())
    }
    return ResweepReport(retracted=sorted(retracted), tainted=sorted(tainted))
