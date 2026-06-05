"""L1 - Integrity: fast, binary, blocking gates.

This is the "commit status" of a data batch: it answers one question only,
"does this clear the thresholds I set?", and emits pass/fail plus a
machine-readable reason. It is deliberately blind to anything it was not
told to assert.

The checks here are implemented with pandas so the pipeline runs with a
minimal dependency footprint. In production you would swap the body of
`gate` for Pandera or Great Expectations - the contract (an IntegrityResult)
stays the same.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import pandas as pd

# Required columns and the dtype family we expect them to belong to.
REQUIRED_COLUMNS: dict[str, str] = {
    "user_id": "integer",
    "score": "float",
    "label": "object",
    "source": "object",       # provenance: where did this row come from
    "ingested_at": "datetime",
}

VALID_LABELS = {"pos", "neg"}

# Identifier/key columns: unique per row, not features. Declared here once and
# imported by L2 so integrity and drift monitoring share a single notion of
# "which columns are identity, not signal". Frozen because L2 aliases it - no
# caller should be able to mutate one view and corrupt the other.
KEY_COLUMNS = frozenset({"user_id"})

# Authored, calibrated thresholds. Each one is registered as a proxy in
# proxy_registry.yaml so L3 can audit whether it still tracks its objective.
NULL_RATE_MAX = 0.02
DUP_RATE_MAX = 0.01

# The calibrated thresholds that MUST be mirrored in proxy_registry.yaml, keyed
# by the proxy id that mirrors them. Structural checks (columns present, dtypes,
# labels, provenance, user_id uniqueness) are validity gates, not calibrated
# proxies, so they are intentionally absent. governance.registry_l1_mismatches
# uses this to catch the registry and the code drifting apart.
PROXY_THRESHOLDS: dict[str, object] = {
    "null_rate_lt_2pct": NULL_RATE_MAX,
    "dup_rate_lt_1pct": DUP_RATE_MAX,
    "score_in_range": [0.0, 1.0],
}


@dataclass
class IntegrityResult:
    """The verdict from L1 plus the reasons behind it."""

    passed: bool
    failures: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        return "pass" if self.passed else "fail"


def _dtype_family(series: pd.Series) -> str:
    if pd.api.types.is_integer_dtype(series):
        return "integer"
    if pd.api.types.is_float_dtype(series):
        return "float"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    return "object"


# Each check returns a failure message, or None when it passes.
Check = Callable[[pd.DataFrame], "str | None"]


def _check_columns_present(df: pd.DataFrame) -> str | None:
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    return f"missing required columns: {missing}" if missing else None


def _check_dtypes(df: pd.DataFrame) -> str | None:
    wrong = {
        col: _dtype_family(df[col])
        for col, want in REQUIRED_COLUMNS.items()
        if col in df.columns and _dtype_family(df[col]) != want
    }
    return f"wrong dtype family: {wrong}" if wrong else None


def _check_user_id_unique(df: pd.DataFrame) -> str | None:
    if "user_id" not in df.columns:
        return None
    dup = int(df["user_id"].duplicated().sum())
    return f"user_id not unique: {dup} duplicates" if dup else None


def _check_score_range(df: pd.DataFrame) -> str | None:
    if "score" not in df.columns:
        return None
    out = df["score"].dropna()
    bad = int(((out < 0.0) | (out > 1.0)).sum())
    return f"score out of [0,1]: {bad} rows" if bad else None


def _check_labels(df: pd.DataFrame) -> str | None:
    if "label" not in df.columns:
        return None
    bad = set(df["label"].dropna().unique()) - VALID_LABELS
    return f"unexpected labels: {sorted(bad)}" if bad else None


def _check_provenance(df: pd.DataFrame) -> str | None:
    if "source" not in df.columns:
        return None
    missing = int(df["source"].isna().sum() + (df["source"] == "").sum())
    return f"rows without provenance: {missing}" if missing else None


def _check_null_rate(df: pd.DataFrame) -> str | None:
    if "score" not in df.columns:
        return None
    rate = float(df["score"].isna().mean())
    return (
        f"null_rate {rate:.3f} exceeds {NULL_RATE_MAX}"
        if rate >= NULL_RATE_MAX
        else None
    )


def _check_dup_rate(df: pd.DataFrame) -> str | None:
    rate = float(df.duplicated().mean())
    return (
        f"dup_rate {rate:.3f} exceeds {DUP_RATE_MAX}"
        if rate >= DUP_RATE_MAX
        else None
    )


CHECKS: list[Check] = [
    _check_columns_present,
    _check_dtypes,
    _check_user_id_unique,
    _check_score_range,
    _check_labels,
    _check_provenance,
    _check_null_rate,
    _check_dup_rate,
]


def gate(df: pd.DataFrame) -> IntegrityResult:
    """Run every L1 check and collect failures.

    Column-presence is a hard prerequisite: if columns are missing the
    remaining checks would raise, so we short-circuit on that one.
    """
    presence = _check_columns_present(df)
    if presence is not None:
        return IntegrityResult(passed=False, failures=[presence])

    failures = [msg for check in CHECKS for msg in (check(df),) if msg is not None]
    return IntegrityResult(passed=not failures, failures=failures)
