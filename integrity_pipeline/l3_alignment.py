"""L3 - Alignment: treat every threshold as a proxy and watch its gap.

Everything L1 and L2 produce is a proxy for some real objective. This layer's
whole job is to police the gap between the proxy and the target - i.e. to catch
Goodhart's law in the act. Its most important output is not "the data is green"
but "is green still meaning what we think it means?" - and the objective it
ultimately tracks is integrity: informational (the data is what it claims) and
intellectual (its provenance and authorship hold).

Three gaps closed relative to the first cut:
  * the audit's OWN thresholds are now read from the registry (`AuditConfig`),
    not buried here - the auditor's knobs stop hiding from the registry discipline;
  * the audit is direction-aware (a lower-is-better objective is judged correctly,
    not inverted), and skips the correlation when it carries no information;
  * `AuditResult` surfaces *un-audited* proxies (too little history) as a coverage
    signal instead of silently skipping them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

try:
    import yaml
except ImportError:  # pragma: no cover - yaml is in requirements
    yaml = None

# Fallback audit thresholds, used only when the registry declares none. The
# registry's `audit_config` block is the source of truth (see AuditConfig).
DEFAULT_MIN_CORRELATION = 0.3
DEFAULT_MAX_GREEN_TARGET_GAP = 0.2
DEFAULT_MIN_HISTORY = 30


@dataclass
class AuditConfig:
    """The audit's own thresholds - registered, not buried (gap 1)."""

    min_correlation: float = DEFAULT_MIN_CORRELATION
    max_green_target_gap: float = DEFAULT_MAX_GREEN_TARGET_GAP
    min_history: int = DEFAULT_MIN_HISTORY

    @classmethod
    def from_registry(cls, path: str | Path) -> "AuditConfig":
        block = load_registry_doc(path).get("audit_config") or {}

        def _num(key, default, cast):
            # An explicit null in the registry falls back to the default rather
            # than crashing cast(None) - a missing value is not a zero threshold.
            val = block.get(key, default)
            return default if val is None else cast(val)

        return cls(
            min_correlation=_num("min_correlation", DEFAULT_MIN_CORRELATION, float),
            max_green_target_gap=_num("max_green_target_gap", DEFAULT_MAX_GREEN_TARGET_GAP, float),
            min_history=_num("min_history", DEFAULT_MIN_HISTORY, int),
        )


@dataclass
class AlignmentAlarm:
    proxy_id: str
    stands_for: str
    proxy_target_corr: float | None
    green_but_missing_target_gap: float
    verdict: str


@dataclass
class AuditResult:
    """Alarms plus coverage: what drifted, and what we could not even audit."""

    alarms: list[AlignmentAlarm] = field(default_factory=list)
    unaudited: list[str] = field(default_factory=list)
    n_proxies: int = 0

    @property
    def ok(self) -> bool:
        return not self.alarms

    @property
    def fully_covered(self) -> bool:
        return not self.unaudited

    def __bool__(self) -> bool:  # truthy when something needs attention
        return bool(self.alarms or self.unaudited)


def load_registry_doc(path: str | Path) -> dict:
    """Load the whole registry document."""
    if yaml is None:
        raise RuntimeError("pyyaml is required to load the proxy registry")
    return yaml.safe_load(Path(path).read_text()) or {}


def load_registry(path: str | Path) -> list[dict]:
    """Load proxy_registry.yaml into a list of proxy records."""
    return load_registry_doc(path).get("proxies", [])


def _meets(metric: pd.Series, target: pd.Series, direction: str) -> pd.Series:
    """Whether the realised metric meets the objective, honouring its direction."""
    return metric <= target if direction == "<=" else metric >= target


def audit_proxies(
    registry_path: str | Path,
    history: pd.DataFrame,
    config: AuditConfig | None = None,
) -> AuditResult:
    """Audit each registered proxy against ground-truth history.

    `history` columns:
        proxy_id          - which proxy this row scores
        proxy_passed      - bool, did the proxy pass for that batch
        true_metric       - float, the realised value of the true objective
        target_value      - float, the objective's pass line
        target_direction  - optional ">=" / "<=" (falls back to the registry)

    Threshold resolution for the audit's own knobs: explicit `config` argument,
    else the registry's `audit_config`, else module defaults.
    """
    registry = load_registry(registry_path)
    cfg = config or AuditConfig.from_registry(registry_path)
    result = AuditResult(n_proxies=len(registry))

    for proxy in registry:
        rows = history[history["proxy_id"] == proxy["id"]]
        if len(rows) < cfg.min_history:
            result.unaudited.append(proxy["id"])
            continue

        direction = (
            str(rows["target_direction"].iloc[0])
            if "target_direction" in rows.columns and rows["target_direction"].notna().any()
            else str(proxy.get("target_direction", ">="))
        )
        passed = rows["proxy_passed"].astype(float)
        metric = rows["true_metric"].astype(float)
        meets = _meets(metric, rows["target_value"], direction)
        # Direction-adjusted metric so "higher = better" regardless of direction.
        adjusted = metric if direction == ">=" else -metric

        green_rate = float(passed.mean())
        target_rate = float(meets.mean())
        gap = green_rate - target_rate

        # Correlate passing with the (adjusted) objective only when both vary;
        # a proxy that consistently meets its objective carries no signal there,
        # so we let the gap be the judge rather than raise a false alarm.
        if passed.nunique() < 2 or adjusted.nunique() < 2:
            corr = None
        else:
            corr = float(np.corrcoef(passed, adjusted)[0, 1])

        drifting = gap > cfg.max_green_target_gap or (
            corr is not None and corr < cfg.min_correlation
        )
        if drifting:
            result.alarms.append(
                AlignmentAlarm(
                    proxy_id=proxy["id"],
                    stands_for=proxy["stands_for"],
                    proxy_target_corr=round(corr, 3) if corr is not None else None,
                    green_but_missing_target_gap=round(gap, 3),
                    verdict="proxy drifting from objective - recalibrate or retire",
                )
            )

    return result
