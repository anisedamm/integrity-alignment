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
MIN_CORRELATION = 0.3
MAX_GREEN_TARGET_GAP = 0.2
MIN_HISTORY = 30  # need enough outcomes before an audit is meaningful


@dataclass
class AlignmentAlarm:
    proxy_id: str
    stands_for: str
    proxy_target_corr: float
    green_but_missing_target_gap: float
    verdict: str


def load_registry(path: str | Path) -> list[dict]:
    """Load proxy_registry.yaml into a list of proxy records."""
    if yaml is None:
        raise RuntimeError("pyyaml is required to load the proxy registry")
    data = yaml.safe_load(Path(path).read_text())
    return data.get("proxies", []) if data else []


def audit_proxies(registry_path: str | Path, history: pd.DataFrame) -> list[AlignmentAlarm]:
    """Audit each registered proxy against ground-truth history.

    `history` columns:
        proxy_id     - which proxy this row scores
        proxy_passed - bool, did the proxy pass for that batch
        true_metric  - float, the realised value of the true objective
        target_value - float, the objective's pass line
    """
    registry = load_registry(registry_path)
    alarms: list[AlignmentAlarm] = []

    for proxy in registry:
        rows = history[history["proxy_id"] == proxy["id"]]
        if len(rows) < MIN_HISTORY:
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

        if corr < MIN_CORRELATION or gap > MAX_GREEN_TARGET_GAP:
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
