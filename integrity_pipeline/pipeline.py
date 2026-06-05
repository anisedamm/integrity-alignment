"""Orchestration: compose L1, L2 and L3 into one run.

  L1 gates the obviously broken (fast, binary, can block the run).
  L2 describes what is actually going on (rich, never blocks).
  L3 audits the gates themselves (is green still meaningful?).

On top of the three layers it runs registry governance: a passing run whose
thresholds are past their review date is itself a kind of false green, so
overdue reviews are surfaced in the headline rather than waved through.

This module has no orchestrator dependency so it runs anywhere. The same
three calls drop cleanly into Prefect/Dagster tasks - see README for the
mapping.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from .l1_integrity import gate, IntegrityResult
from .l2_observation import observe, Observation
from .l3_alignment import audit_alignment, AuditResult
from .governance import reviews_overdue, OverdueReview


@dataclass
class PipelineReport:
    integrity: IntegrityResult
    observation: Observation | None = None
    alignment: AuditResult | None = None
    overdue_reviews: list[OverdueReview] = field(default_factory=list)

    @property
    def alignment_alarms(self):
        """Drift alarms from L3 (empty when alignment was not run)."""
        return self.alignment.alarms if self.alignment else []

    @property
    def headline(self) -> str:
        """The metric that matters: not '% green' but proxy-target health.

        A clean run says so; anything less spells out *why* - drift, coverage
        gaps, or lapsed reviews - so 'passed' never quietly hides a problem.
        """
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
            return "PASSED L1; proxies tracking their objectives"
        return "PASSED L1, but " + "; ".join(concerns)


def run_pipeline(
    batch: pd.DataFrame,
    reference: pd.DataFrame | None = None,
    history: pd.DataFrame | None = None,
    registry_path: str | Path = "proxy_registry.yaml",
    block_on_l1: bool = True,
    review_as_of: date | None = None,
) -> PipelineReport:
    """Run the three layers in order, then check registry governance.

    L1 can block: when `block_on_l1` is True a failing gate short-circuits
    the run, because there is no point describing or auditing data we have
    already rejected. Set it False to observe rejected batches anyway
    (useful when debugging *why* a batch failed).

    `reference` enables L2 observation; `history` enables the L3 alignment
    audit. Once L1 passes, registered thresholds are checked for lapsed
    reviews (`review_as_of` defaults to today) regardless of the other inputs.
    """
    integrity = gate(batch)
    report = PipelineReport(integrity=integrity)

    if not integrity.passed and block_on_l1:
        return report

    if reference is not None:
        report.observation = observe(reference, batch)

    if history is not None:
        report.alignment = audit_alignment(registry_path, history)

    # Governance is an add-on, not the core verdict: a missing/unresolvable
    # registry (e.g. the relative default path from a non-repo-root cwd) must
    # not crash a run that otherwise passed L1. Check reviews only when the
    # registry is actually there; when history was supplied, audit_alignment
    # above already surfaces a bad path loudly.
    if Path(registry_path).exists():
        report.overdue_reviews = reviews_overdue(registry_path, as_of=review_as_of)

    return report
