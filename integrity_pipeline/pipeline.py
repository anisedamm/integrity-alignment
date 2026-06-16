"""Orchestration: compose L1, L2 and L3 into one run.

  L1 gates the obviously broken (fast, binary, can block the run).
  L2 describes what is actually going on (rich, never blocks).
  L3 audits the gates themselves (is green still meaningful?), and governance
     enforces that the lines doing the gating are still reviewed.

This module has no orchestrator dependency so it runs anywhere. The same calls
drop cleanly into Prefect/Dagster tasks - see README for the mapping.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .l1_integrity import gate, IntegrityResult
from .l2_observation import observe, Observation
from .l3_alignment import audit_proxies, AuditResult


@dataclass
class PipelineReport:
    integrity: IntegrityResult
    observation: Observation | None = None
    alignment: AuditResult | None = None
    reviews_overdue: list = field(default_factory=list)

    @property
    def headline(self) -> str:
        """The metric that matters: not '% green' but proxy-target health,
        audit coverage, and whether the gating lines are still reviewed."""
        if not self.integrity.passed:
            return f"BLOCKED at L1: {self.integrity.failures}"

        concerns: list[str] = []
        if self.alignment and self.alignment.alarms:
            ids = [a.proxy_id for a in self.alignment.alarms]
            concerns.append(f"{len(ids)} proxy(ies) drifting: {ids}")
        if self.alignment and self.alignment.unaudited:
            concerns.append(f"{len(self.alignment.unaudited)} un-audited (low history)")
        if self.reviews_overdue:
            ids = [r.entry_id for r in self.reviews_overdue]
            concerns.append(f"{len(ids)} lapsed review(s): {ids}")

        if concerns:
            return "PASSED L1, but " + "; ".join(concerns)
        return (
            "PASSED L1; proxies tracking their objectives, full audit coverage, "
            "no lapsed reviews"
        )


def run_pipeline(
    batch: pd.DataFrame,
    reference: pd.DataFrame | None = None,
    history: pd.DataFrame | None = None,
    registry_path: str | Path = "proxy_registry.yaml",
    block_on_l1: bool = True,
) -> PipelineReport:
    """Run the three layers in order, then enforce review governance.

    L1 can block: when `block_on_l1` is True a failing gate short-circuits the
    run, because there is no point describing or auditing data we have already
    rejected. Set it False to observe rejected batches anyway.
    """
    integrity = gate(batch)
    report = PipelineReport(integrity=integrity)

    if not integrity.passed and block_on_l1:
        return report

    if reference is not None:
        report.observation = observe(reference, batch)

    if history is not None:
        report.alignment = audit_proxies(registry_path, history)

    # Enforce reviews only when the registry resolves; a missing registry (e.g.
    # a non-root cwd) must never crash the core verdict - import locally and
    # fail soft, mirroring L3's tolerance.
    try:
        from .governance import reviews_overdue

        report.reviews_overdue = reviews_overdue(registry_path)
    except FileNotFoundError:
        report.reviews_overdue = []

    return report
