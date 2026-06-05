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

from dataclasses import dataclass, field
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


@dataclass
class AuditResult:
    """Outcome of an alignment audit over the whole registry.

    Three states, not one: proxies that *alarmed* (drifting), proxies actually
    *audited* (enough history to judge), and proxies left *unaudited* (too few
    outcomes to say anything). The last is a coverage blind spot - "we have no
    idea if this still tracks" is its own risk - so it is surfaced, not hidden.
    """

    alarms: list[AlignmentAlarm] = field(default_factory=list)
    audited: list[str] = field(default_factory=list)
    unaudited: list[str] = field(default_factory=list)


def _meets_target(metric: pd.Series, target_value: float, direction: str) -> pd.Series:
    """Boolean: did the realised metric clear the objective, honouring direction."""
    if direction == "<=":
        return metric <= target_value
    return metric >= target_value


def audit_alignment(
    registry_path: str | Path,
    history: pd.DataFrame,
    config: AuditConfig | None = None,
) -> AuditResult:
    """Audit every registered proxy against ground-truth history.

    `history` columns:
        proxy_id     - which proxy this row scores
        proxy_passed - bool, did the proxy pass for that batch
        true_metric  - float, the realised value of the true objective
        target_value - float, fallback pass line if the registry omits one

    The objective's pass line and direction come from the registry
    (`target_value` / `target_direction`), so the objective is declared once;
    the history's `target_value` column is only a fallback. `config` supplies
    the auditor's own thresholds (registry `audit_config`, else defaults).

    The alignment signal is the agreement between *passing the proxy* and
    *meeting the objective* - direction-aware, so a lower-is-better objective
    (e.g. calibration error) is judged correctly rather than inverted.
    """
    registry = load_registry(registry_path)
    if config is None:
        config = AuditConfig.from_registry(registry_path)

    result = AuditResult()
    for proxy in registry:
        pid = proxy["id"]
        rows = history[history["proxy_id"] == pid]
        if len(rows) < config.min_history:
            result.unaudited.append(pid)
            continue
        result.audited.append(pid)

        direction = proxy.get("target_direction", ">=")
        if "target_value" in proxy:
            meets = _meets_target(
                rows["true_metric"], float(proxy["target_value"]), direction
            )
        else:  # fall back to a per-row target carried in the history
            meets = rows["true_metric"] >= rows["target_value"]

        passed = rows["proxy_passed"].astype(float)
        meets_f = meets.astype(float)
        # Agreement between passing and meeting the objective. Undefined when
        # either never varies (e.g. always-green) -> treat as 0 (no signal).
        if passed.nunique() < 2 or meets_f.nunique() < 2:
            corr = 0.0
        else:
            corr = float(np.corrcoef(passed, meets_f)[0, 1])

        green_rate = float(passed.mean())
        target_rate = float(meets_f.mean())
        gap = green_rate - target_rate

        if corr < config.min_correlation or gap > config.max_green_target_gap:
            result.alarms.append(
                AlignmentAlarm(
                    proxy_id=pid,
                    stands_for=proxy["stands_for"],
                    proxy_target_corr=round(corr, 3),
                    green_but_missing_target_gap=round(gap, 3),
                    verdict="proxy drifting from objective - recalibrate or retire",
                )
            )

    return result


def audit_proxies(
    registry_path: str | Path,
    history: pd.DataFrame,
    config: AuditConfig | None = None,
) -> list[AlignmentAlarm]:
    """Back-compat wrapper: just the drift alarms from a full alignment audit."""
    return audit_alignment(registry_path, history, config).alarms
