"""The out-of-band governance sweep - the offline counterpart to run_pipeline.

`run_pipeline` is the per-batch ingest path (P1 -> store/quarantine -> L1/L2/L3).
This is the scheduled half the spine was built for, composed into one call:

  - re-gate the persistent store against the current registries (revocation
    propagation + lineage taint),
  - check lapsed reviews across all three governed registries, and
  - audit rights drift over the store + accruing rights events,
  - and surface how many records await human adjudication.

It composes the existing functions in the right order so a caller does not have
to assemble them by hand; like run_pipeline it has no orchestrator dependency.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable

from .p1_provenance import RefStatus, default_resolve_ref, load_source_registry
from .provenance_store import ProvenanceStore, resweep, SweepReport
from .governance import all_reviews_overdue, OverdueReview
from .p3_rights_audit import audit_rights, RightsEvent, RightsAuditReport
from .quarantine import Quarantine


@dataclass
class GovernanceSweepReport:
    resweep: SweepReport = field(default_factory=SweepReport)
    overdue_reviews: list[OverdueReview] = field(default_factory=list)
    rights: RightsAuditReport | None = None
    quarantine_pending: int = 0

    @property
    def headline(self) -> str:
        parts = [self.resweep.headline]
        if self.overdue_reviews:
            parts.append(f"{len(self.overdue_reviews)} review(s) overdue")
        if self.rights is not None:
            parts.append(self.rights.headline)
        if self.quarantine_pending:
            parts.append(f"{self.quarantine_pending} awaiting adjudication")
        return "; ".join(parts)


def governance_sweep(
    store: ProvenanceStore,
    *,
    source_registry_path: str | Path = "trusted_source_registry.yaml",
    proxy_registry_path: str | Path = "proxy_registry.yaml",
    rights_registry_path: str | Path = "rights_registry.yaml",
    events: list[RightsEvent] | None = None,
    quarantine: Quarantine | None = None,
    resolve_ref: Callable[[str], RefStatus] = default_resolve_ref,
    as_of: date | None = None,
) -> GovernanceSweepReport:
    """Run the scheduled governance pass over a persistent store.

    Re-gates the store (a missing source registry is skipped rather than flipping
    every record to BLOCKED), checks reviews across the three registries, audits
    rights when `events` are supplied, and reports the adjudication backlog.
    """
    if Path(source_registry_path).exists():
        sweep = resweep(store, load_source_registry(source_registry_path), resolve_ref=resolve_ref)
    else:
        sweep = SweepReport()

    overdue = all_reviews_overdue(
        proxy_registry_path, source_registry_path, rights_registry_path, as_of=as_of
    )
    rights = audit_rights(store, events) if events is not None else None
    pending = len(quarantine.pending()) if quarantine is not None else 0

    return GovernanceSweepReport(sweep, overdue, rights, pending)
