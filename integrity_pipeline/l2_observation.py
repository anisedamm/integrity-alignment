"""L2 - Observation: describe the nature of the data, do not judge it.

This is the layer a pass/fail gate does not have. It never blocks and never
returns a verdict; it returns a *description* - distribution shape, drift,
and where the surprises live - so a human or a downstream policy can decide
what the change means.

Implemented with pandas/scipy for a light footprint. In production you would
swap the body for Evidently or whylogs; the contract (an Observation) is
unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .l1_integrity import KEY_COLUMNS

# A feature is flagged as "drifted" when its population stability index
# crosses this line. PSI is descriptive, not a gate: we report how much and
# where, not pass/fail.
PSI_DRIFT_THRESHOLD = 0.2

# Identifier/key columns are numeric but carry no distribution to monitor - a
# row's position in the keyspace is not a feature, so "drift" on it is noise.
# Sourced from L1 (single definition of the keyspace) and excluded from PSI by
# default; override by passing `feature_cols` explicitly.
NON_FEATURE_COLUMNS = KEY_COLUMNS


@dataclass
class Observation:
    """A description of a batch relative to a reference. Never a verdict."""

    n_rows: int
    drifted_columns: list[str] = field(default_factory=list)
    psi_by_column: dict[str, float] = field(default_factory=dict)
    profile: dict[str, dict] = field(default_factory=dict)

    @property
    def dataset_drift(self) -> bool:
        return bool(self.drifted_columns)

    @property
    def share_drifted(self) -> float:
        return len(self.drifted_columns) / max(len(self.psi_by_column), 1)


def _psi(reference: pd.Series, current: pd.Series, bins: int = 10) -> float:
    """Population Stability Index between two numeric distributions."""
    ref = reference.dropna()
    cur = current.dropna()
    if ref.empty or cur.empty:
        return 0.0

    quantiles = np.linspace(0, 1, bins + 1)
    edges = np.unique(np.quantile(ref, quantiles))
    if edges.size < 2:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf

    ref_pct = np.histogram(ref, bins=edges)[0] / len(ref)
    cur_pct = np.histogram(cur, bins=edges)[0] / len(cur)

    eps = 1e-6  # avoid div-by-zero / log(0) in empty bins
    ref_pct = np.clip(ref_pct, eps, None)
    cur_pct = np.clip(cur_pct, eps, None)
    return float(np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct)))


def _profile_column(series: pd.Series) -> dict:
    desc: dict[str, float] = {
        "null_rate": float(series.isna().mean()),
        "n_unique": int(series.nunique(dropna=True)),
    }
    if pd.api.types.is_numeric_dtype(series):
        s = series.dropna()
        if not s.empty:
            desc.update(
                mean=float(s.mean()),
                std=float(s.std()),
                min=float(s.min()),
                max=float(s.max()),
            )
    return desc


def observe(
    reference_df: pd.DataFrame,
    current_df: pd.DataFrame,
    feature_cols: list[str] | None = None,
) -> Observation:
    """Describe `current_df` against `reference_df`. Emits, never gates.

    Drift (PSI) is computed over numeric *features*. When `feature_cols` is
    given it is the explicit allow-list; otherwise every shared numeric column
    is used except identifier/key columns (`NON_FEATURE_COLUMNS`), whose "drift"
    would be meaningless. The full per-column profile still covers every column.
    """
    if feature_cols is None:
        numeric_cols = [
            c
            for c in current_df.columns
            if c in reference_df.columns
            and c not in NON_FEATURE_COLUMNS
            and pd.api.types.is_numeric_dtype(current_df[c])
        ]
    else:
        numeric_cols = [
            c
            for c in feature_cols
            if c in current_df.columns
            and c in reference_df.columns
            and pd.api.types.is_numeric_dtype(current_df[c])
        ]

    psi_by_column = {
        col: _psi(reference_df[col], current_df[col]) for col in numeric_cols
    }
    drifted = [c for c, v in psi_by_column.items() if v >= PSI_DRIFT_THRESHOLD]
    profile = {c: _profile_column(current_df[c]) for c in current_df.columns}

    return Observation(
        n_rows=len(current_df),
        drifted_columns=drifted,
        psi_by_column=psi_by_column,
        profile=profile,
    )
