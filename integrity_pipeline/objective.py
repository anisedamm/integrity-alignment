"""Compute the objective - so L3 audits a measured value, not a stipulated one.

Gap 2 closed. The original L3 back-tested each proxy against a `true_metric` a
caller typed into the history - which is itself just another assertion, the very
thing the alignment layer exists to distrust. This module *computes* the realised
objective (recall, from labels and scores) so L3 judges a measured number.
Declared alignment becomes verified alignment.

Recall is a higher-is-better objective; this module refuses to build an audit
history for a lower-is-better proxy (e.g. calibration error) rather than silently
producing an inverted, meaningless audit. Pure pandas, no new dependency.
"""

from __future__ import annotations

from typing import Iterable

import pandas as pd

DEFAULT_DECISION_THRESHOLD = 0.5
DEFAULT_POSITIVE_LABEL = "pos"


def recall_at_threshold(
    df: pd.DataFrame,
    *,
    decision_threshold: float = DEFAULT_DECISION_THRESHOLD,
    positive_label: str = DEFAULT_POSITIVE_LABEL,
    score_col: str = "score",
    label_col: str = "label",
) -> float:
    """Realised recall on a batch: of the truly-positive rows, the fraction the
    model (score >= decision_threshold) would have caught.

    Returns 0.0 when there are no positive rows, so an empty objective can never
    masquerade as a met one.
    """
    actual_pos = df[label_col] == positive_label
    n_pos = int(actual_pos.sum())
    if n_pos == 0:
        return 0.0
    predicted_pos = df[score_col] >= decision_threshold
    true_pos = int((actual_pos & predicted_pos).sum())
    return true_pos / n_pos


def build_alignment_history(
    observations: Iterable[tuple[pd.DataFrame, bool]],
    *,
    proxy_id: str,
    target_value: float,
    target_direction: str = ">=",
    decision_threshold: float = DEFAULT_DECISION_THRESHOLD,
    positive_label: str = DEFAULT_POSITIVE_LABEL,
) -> pd.DataFrame:
    """Assemble the audit history L3 consumes, with a *computed* true_metric.

    `observations` is an iterable of (batch_df, proxy_passed). For each, we record
    whether the proxy passed and the measured objective (recall) for that batch.

    Refuses a lower-is-better objective: recall cannot represent one, and building
    the history anyway would invert the audit.
    """
    if target_direction != ">=":
        raise ValueError(
            f"recall is a higher-is-better objective; cannot build an alignment "
            f"history for a '{target_direction}' (lower-is-better) proxy '{proxy_id}'"
        )
    rows = []
    for batch, passed in observations:
        rows.append(
            {
                "proxy_id": proxy_id,
                "proxy_passed": bool(passed),
                "true_metric": recall_at_threshold(
                    batch,
                    decision_threshold=decision_threshold,
                    positive_label=positive_label,
                ),
                "target_value": target_value,
                "target_direction": target_direction,
            }
        )
    return pd.DataFrame(rows)
