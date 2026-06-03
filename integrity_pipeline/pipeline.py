"""Orchestration: compose L1, L2 and L3 into one run.

  L1 gates the obviously broken (fast, binary, can block the run).
  L2 describes what is actually going on (rich, never blocks).
  L3 audits the gates themselves (is green still meaningful?).

This module has no orchestrator dependency so it runs anywhere. The same
three calls drop cleanly into Prefect/Dagster tasks - see README for the
mapping.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .l1_integrity import gate, IntegrityResult
from .l2_observation import observe, Observation
from .l3_alignment import audit_proxies, AlignmentAlarm


@dataclass
class PipelineReport:
    integrity: IntegrityResult
    observation: Observation | None = None
    alignment_alarms: list[AlignmentAlarm] = field(default_factory=list)

    @property
    def headline(self) -> str:
        """The metric that matters: not '% green' but proxy-target health."""
        if not self.integrity.passed:
            return f"BLOCKED at L1: {self.integrity.failures}"
        if self.alignment_alarms:
            ids = [a.proxy_id for a in self.alignment_alarms]
            return f"PASSED L1, but {len(ids)} proxy(ies) drifting: {ids}"
        return "PASSED L1; proxies tracking their objectives"


def run_pipeline(
    batch: pd.DataFrame,
    reference: pd.DataFrame | None = None,
    history: pd.DataFrame | None = None,
    registry_path: str | Path = "proxy_registry.yaml",
    block_on_l1: bool = True,
) -> PipelineReport:
    """Run the three layers in order.

    L1 can block: when `block_on_l1` is True a failing gate short-circuits
    the run, because there is no point describing or auditing data we have
    already rejected. Set it False to observe rejected batches anyway
    (useful when debugging *why* a batch failed).
    """
    integrity = gate(batch)
    report = PipelineReport(integrity=integrity)

    if not integrity.passed and block_on_l1:
        return report

    if reference is not None:
        report.observation = observe(reference, batch)

    if history is not None:
        report.alignment_alarms = audit_proxies(registry_path, history)

    return report
