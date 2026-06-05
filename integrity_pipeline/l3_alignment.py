"""L3 - Alignment: treat every threshold as a proxy and watch its gap.

Everything L1 and L2 produce is a proxy for some real objective. This layer's
whole job is to police the gap between the proxy and the target - i.e. to
catch Goodhart's law in the act. Its most important output is not "the data
is green" but "is green still meaning what we think it means?"

It reads the proxy registry (which records, for every threshold, the
objective it stands for and who calibrated it) and back-tests each proxy
against ground-truth outcomes as they arrive.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

try:
    import yaml
except ImportError:  # pragma: no cover - yaml is in requirements
    yaml = None

# A proxy is "drifting" from its objective when passing it stops predicting
# the true metric, or when it goes green while the objective is being missed.
# These are the auditor's *own* thresholds; they are registered (with
# provenance) under `audit_config` in the registry and loaded via AuditConfig.
# The values below are only the fallback when the registry omits one.
DEFAULT_MIN_CORRELATION = 0.3
DEFAULT_MAX_GREEN_TARGET_GAP = 0.2
DEFAULT_MIN_HISTORY = 30  # need enough outcomes before an audit is meaningful


@dataclass
class AlignmentAlarm:
    proxy_id: str
    stands_for: str
    proxy_target_corr: float
    green_but_missing_target_gap: float
    verdict: str


@dataclass
class AuditConfig:
    """L3's own thresholds - the knobs the auditor judges proxies by.

    Loaded from the registry's `audit_config` block so the auditor's lines are
    as explicit and attributed as the proxies it polices. Registering them does
    not make them audited (nothing audits the auditor); it just stops them from
    hiding as constants.
    """

    min_correlation: float = DEFAULT_MIN_CORRELATION
    max_green_target_gap: float = DEFAULT_MAX_GREEN_TARGET_GAP
    min_history: int = DEFAULT_MIN_HISTORY

    @classmethod
    def from_registry(cls, path: str | Path) -> "AuditConfig":
        cfg = read_registry_file(path).get("audit_config") or {}

        def _val(key: str, default):
            entry = cfg.get(key)
            return entry.get("value", default) if isinstance(entry, dict) else default

        return cls(
            min_correlation=float(_val("min_correlation", DEFAULT_MIN_CORRELATION)),
            max_green_target_gap=float(
                _val("max_green_target_gap", DEFAULT_MAX_GREEN_TARGET_GAP)
            ),
            min_history=int(_val("min_history", DEFAULT_MIN_HISTORY)),
        )


def read_registry_file(path: str | Path) -> dict:
    """Read the whole registry YAML into a dict (proxies + audit_config)."""
    if yaml is None:
        raise RuntimeError("pyyaml is required to load the proxy registry")
    return yaml.safe_load(Path(path).read_text()) or {}


def load_registry(path: str | Path) -> list[dict]:
    """Load proxy_registry.yaml into a list of proxy records."""
    return read_registry_file(path).get("proxies", [])


def audit_proxies(
    registry_path: str | Path,
    history: pd.DataFrame,
    config: AuditConfig | None = None,
) -> list[AlignmentAlarm]:
    """Audit each registered proxy against ground-truth history.

    `history` columns:
        proxy_id     - which proxy this row scores
        proxy_passed - bool, did the proxy pass for that batch
        true_metric  - float, the realised value of the true objective
        target_value - float, the objective's pass line

    `config` supplies the auditor's own thresholds; when omitted they are read
    from the registry's `audit_config` block (falling back to module defaults).
    """
    registry = load_registry(registry_path)
    if config is None:
        config = AuditConfig.from_registry(registry_path)
    alarms: list[AlignmentAlarm] = []

    for proxy in registry:
        rows = history[history["proxy_id"] == proxy["id"]]
        if len(rows) < config.min_history:
            continue

        passed = rows["proxy_passed"].astype(float)
        # Correlation is undefined if the proxy never varied; treat as 0.
        if passed.nunique() < 2 or rows["true_metric"].nunique() < 2:
            corr = 0.0
        else:
            corr = float(np.corrcoef(passed, rows["true_metric"])[0, 1])

        green_rate = float(passed.mean())
        target_rate = float((rows["true_metric"] >= rows["target_value"]).mean())
        gap = green_rate - target_rate

        if corr < config.min_correlation or gap > config.max_green_target_gap:
            alarms.append(
                AlignmentAlarm(
                    proxy_id=proxy["id"],
                    stands_for=proxy["stands_for"],
                    proxy_target_corr=round(corr, 3),
                    green_but_missing_target_gap=round(gap, 3),
                    verdict="proxy drifting from objective - recalibrate or retire",
                )
            )

    return alarms
