"""Orchestration: compose P1, L1, L2 and L3 into one run.

  P1 gates provenance (may we use this at all?) - blocks before anything else.
  L1 gates the obviously broken (fast, binary, can block the run).
  L2 describes what is actually going on (rich, never blocks).
  L3 audits the gates themselves (is green still meaningful?).

P1 runs first because there is no point checking the integrity of data we have
no right to use. Provenance attaches at batch granularity (one or more blocks
describing the batch's origin; rows inherit). On top of the layers it runs
registry governance: a passing run whose thresholds are past their review date
is itself a kind of false green, so overdue reviews are surfaced rather than
waved through.

P3 is deliberately absent here: its ground truth is lagging, so it is an
out-of-band, scheduled audit over a persistent store, not a per-run stage.

This module has no orchestrator dependency so it runs anywhere.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable

import pandas as pd

from .l1_integrity import gate, IntegrityResult
from .l2_observation import observe, Observation
from .l3_alignment import audit_alignment, AuditResult
from .governance import reviews_overdue, OverdueReview
from .p1_provenance import (
    gate_batch,
    load_source_registry,
    BatchProvenanceReport,
    ProvenanceResult,
    Verdict,
    RefStatus,
    default_resolve_ref,
)
from .provenance_store import ProvenanceStore
from .quarantine import Quarantine


@dataclass
class PipelineReport:
    integrity: IntegrityResult | None = None
    provenance: BatchProvenanceReport | None = None
    observation: Observation | None = None
    alignment: AuditResult | None = None
    overdue_reviews: list[OverdueReview] = field(default_factory=list)

    @property
    def alignment_alarms(self):
        """Drift alarms from L3 (empty when alignment was not run)."""
        return self.alignment.alarms if self.alignment else []

    @property
    def provenance_admitted(self) -> bool:
        """True when P1 was not run, or ran and admitted every record."""
        return self.provenance is None or self.provenance.admits_all

    @property
    def headline(self) -> str:
        """The metric that matters: not '% green' but where a run stands.

        A clean run says so; anything less spells out *why* - tainted provenance,
        integrity failure, drift, coverage gaps, or lapsed reviews - so 'passed'
        never quietly hides a problem.
        """
        if not self.provenance_admitted:
            return f"BLOCKED at P1: {self.provenance.headline}"
        if self.integrity is None:
            return "not evaluated"
        if not self.integrity.passed:
            return f"BLOCKED at L1: {self.integrity.failures}"

        concerns: list[str] = []
        if self.alignment_alarms:
            ids = [a.proxy_id for a in self.alignment_alarms]
            concerns.append(f"{len(ids)} proxy(ies) drifting: {ids}")
        if self.alignment and self.alignment.unaudited:
            ids = self.alignment.unaudited
            concerns.append(f"{len(ids)} proxy(ies) never back-tested: {ids}")
        if self.overdue_reviews:
            ids = [o.item_id for o in self.overdue_reviews]
            concerns.append(f"{len(ids)} threshold(s) past review: {ids}")

        if not concerns:
            return "PASSED P1+L1; proxies tracking their objectives"
        return "PASSED P1+L1, but " + "; ".join(concerns)


def _gate_provenance_stage(
    provenance: dict | list[dict],
    source_registry_path: str | Path,
    resolve_ref: Callable[[str], RefStatus],
    use_jurisdiction: str | None = None,
) -> BatchProvenanceReport:
    """Run P1 over the batch's provenance block(s), failing closed."""
    blocks = provenance if isinstance(provenance, list) else [provenance]
    if Path(source_registry_path).exists():
        return gate_batch(
            blocks,
            load_source_registry(source_registry_path),
            resolve_ref=resolve_ref,
            use_jurisdiction=use_jurisdiction,
        )
    # No registry to verify against -> we cannot establish a right to use the
    # data, so it is UNVERIFIABLE, never admitted (fail closed, not open).
    return BatchProvenanceReport(
        [
            ProvenanceResult(
                b.get("record_id") if isinstance(b, dict) else None,
                Verdict.UNVERIFIABLE,
                ["source registry unavailable"],
            )
            for b in blocks
        ]
    )


def run_pipeline(
    batch: pd.DataFrame,
    reference: pd.DataFrame | None = None,
    history: pd.DataFrame | None = None,
    registry_path: str | Path = "proxy_registry.yaml",
    block_on_l1: bool = True,
    review_as_of: date | None = None,
    provenance: dict | list[dict] | None = None,
    source_registry_path: str | Path = "trusted_source_registry.yaml",
    block_on_p1: bool = True,
    resolve_ref: Callable[[str], RefStatus] = default_resolve_ref,
    store: ProvenanceStore | None = None,
    quarantine: Quarantine | None = None,
    use_jurisdiction: str | None = None,
) -> PipelineReport:
    """Run P1 then the three layers in order, then check registry governance.

    `provenance` (a block, or list of blocks, describing the batch's origin)
    enables the P1 provenance gate. When P1 does not admit every record and
    `block_on_p1` is True, the run short-circuits *before* L1 - there is no
    point checking the integrity of data we may not use. Set it False to run
    the integrity layers anyway (debugging).

    L1 can likewise block via `block_on_l1`. `reference` enables L2 observation;
    `history` enables the L3 alignment audit. Once L1 passes, registered
    thresholds are checked for lapsed reviews (`review_as_of` defaults to today).
    """
    report = PipelineReport()

    # P1 - provenance, before anything else.
    if provenance is not None:
        report.provenance = _gate_provenance_stage(
            provenance, source_registry_path, resolve_ref, use_jurisdiction
        )
        # Persist identity so the spine (re-gating sweep, P3) has something to
        # stand on - ingestion is no longer a one-shot that forgets the record.
        blocks = provenance if isinstance(provenance, list) else [provenance]
        for b, res in zip(blocks, report.provenance.results):
            if store is not None:
                try:
                    store.add(b, res)
                except ValueError:
                    pass  # no record_id -> cannot persist this one
            # Non-admitted records are held for adjudication, never dropped.
            if quarantine is not None and not res.passed:
                quarantine.add(b, res)
        if not report.provenance.admits_all and block_on_p1:
            return report

    # L1 - integrity.
    report.integrity = gate(batch)
    if not report.integrity.passed and block_on_l1:
        return report

    if reference is not None:
        report.observation = observe(reference, batch)

    if history is not None:
        report.alignment = audit_alignment(registry_path, history)

    # Governance is an add-on, not the core verdict: a missing/unresolvable
    # registry (e.g. the relative default path from a non-repo-root cwd) must
    # not crash a run that otherwise passed. Check reviews only when the
    # registry is actually there; when history was supplied, audit_alignment
    # above already surfaces a bad path loudly.
    if Path(registry_path).exists():
        report.overdue_reviews = reviews_overdue(registry_path, as_of=review_as_of)

    return report
