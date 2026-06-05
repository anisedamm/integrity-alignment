"""Objective layer: compute the *real* metric a proxy stands for.

L3 audits each proxy against a `true_metric`, but a true_metric typed in by
hand is just one more assertion - the very thing this pipeline distrusts. This
module closes the loop the registry only *declares*: `null_rate_lt_2pct`
stands_for "downstream prediction recall >= 0.85", so here we actually compute
recall from labels and model scores and feed the realised value into the audit.

That is the difference between *asserting* alignment and *verifying* it: the
number L3 judges is now derived from ground truth, not stipulated.

Implemented with numpy/pandas for a light footprint; in production the metric
would come from your model-evaluation store. The contract (an L3 history frame)
is unchanged.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from .l3_alignment import read_registry_file


def registry_target(registry_path: str | Path, proxy_id: str) -> float:
    """The objective's pass line for a proxy, read from the registry.

    One source of truth: the target is declared once in proxy_registry.yaml and
    read here, instead of being retyped at every call site.
    """
    for proxy in read_registry_file(registry_path).get("proxies", []):
        if proxy["id"] == proxy_id:
            if "target_value" not in proxy:
                raise KeyError(f"proxy '{proxy_id}' has no target_value in registry")
            return float(proxy["target_value"])
    raise KeyError(f"proxy '{proxy_id}' not found in registry")


def recall_at_threshold(
    y_true: Iterable,
    y_score: Iterable[float],
    decision_threshold: float = 0.5,
    positive: str = "pos",
) -> float:
    """Realised recall of the positive class at a decision threshold.

    recall = true positives / actual positives. Returns 0.0 when there are no
    positives to recall (an empty objective is treated as unmet, not perfect).
    """
    truth = np.asarray(list(y_true))
    score = np.asarray(list(y_score), dtype=float)

    actual_pos = truth == positive
    n_pos = int(actual_pos.sum())
    if n_pos == 0:
        return 0.0

    predicted_pos = score >= decision_threshold
    true_pos = int(np.logical_and(actual_pos, predicted_pos).sum())
    return true_pos / n_pos


def build_alignment_history(
    batches: Iterable[tuple[pd.DataFrame, bool]],
    proxy_id: str,
    target_value: float | None = None,
    *,
    registry_path: str | Path = "proxy_registry.yaml",
    decision_threshold: float = 0.5,
    label_col: str = "label",
    score_col: str = "score",
) -> pd.DataFrame:
    """Build an L3 `history` frame by *computing* the realised objective.

    `batches` is a sequence of `(batch_df, proxy_passed)` pairs - one per
    historical run. For each, the true objective (recall) is computed from the
    batch's own labels and scores, so the proxy-to-target audit runs on a
    measured value rather than a stipulated one.

    `target_value` is the objective's pass line; when omitted it is read from
    the registry (`registry_target`), so the target is declared once there
    rather than retyped here.
    """
    if target_value is None:
        target_value = registry_target(registry_path, proxy_id)

    rows = []
    for batch, proxy_passed in batches:
        realised = recall_at_threshold(
            batch[label_col], batch[score_col], decision_threshold
        )
        rows.append(
            {
                "proxy_id": proxy_id,
                "proxy_passed": bool(proxy_passed),
                "true_metric": realised,
                "target_value": float(target_value),
            }
        )

    return pd.DataFrame(
        rows,
        columns=["proxy_id", "proxy_passed", "true_metric", "target_value"],
    )
