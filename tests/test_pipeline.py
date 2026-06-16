"""End-to-end test exercising all three layers on synthetic data."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from integrity_pipeline import gate, observe, audit_proxies, run_pipeline

REGISTRY = Path(__file__).resolve().parents[1] / "proxy_registry.yaml"


def make_batch(n: int = 1000, seed: int = 0) -> pd.DataFrame:
    """A clean, schema-valid batch."""
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "user_id": np.arange(n),
            "score": rng.uniform(0, 1, n),
            "label": rng.choice(["pos", "neg"], n),
            "source": "ingest-a",
            "ingested_at": pd.Timestamp("2026-06-01"),
        }
    )


# --- L1 Integrity ---------------------------------------------------------

def test_l1_passes_clean_batch():
    assert gate(make_batch()).passed


def test_l1_blocks_out_of_range_score():
    df = make_batch()
    df.loc[0, "score"] = 1.5
    result = gate(df)
    assert not result.passed
    assert any("score out of" in f for f in result.failures)


def test_l1_blocks_missing_provenance():
    df = make_batch()
    df.loc[:50, "source"] = ""
    result = gate(df)
    assert not result.passed
    assert any("provenance" in f for f in result.failures)


def test_l1_blocks_duplicate_user_ids():
    df = make_batch()
    df.loc[1, "user_id"] = 0
    assert not gate(df).passed


# --- L2 Observation -------------------------------------------------------

def test_l2_describes_without_judging():
    ref = make_batch(seed=1)
    cur = make_batch(seed=1)
    obs = observe(ref, cur)
    # identical distributions -> no drift, but we still get a full profile
    assert not obs.dataset_drift
    assert "score" in obs.profile


def test_l2_detects_drift_location():
    ref = make_batch(seed=1)
    cur = make_batch(seed=1)
    cur["score"] = cur["score"] * 0.2 + 0.8  # shift the score distribution up
    obs = observe(ref, cur)
    assert obs.dataset_drift
    assert "score" in obs.drifted_columns


# --- L3 Alignment ---------------------------------------------------------

def _history(proxy_id: str, n: int, aligned: bool) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    passed = rng.integers(0, 2, n).astype(bool)
    if aligned:
        # true metric tracks the proxy: passing -> high metric
        true_metric = np.where(passed, 0.9, 0.6) + rng.normal(0, 0.02, n)
    else:
        # proxy is green but the objective is independent of it (Goodhart)
        true_metric = np.full(n, 0.6) + rng.normal(0, 0.02, n)
        passed[:] = True
    return pd.DataFrame(
        {
            "proxy_id": proxy_id,
            "proxy_passed": passed,
            "true_metric": true_metric,
            "target_value": 0.85,
        }
    )


def test_l3_no_alarm_when_proxy_tracks_objective():
    hist = _history("null_rate_lt_2pct", n=100, aligned=True)
    assert audit_proxies(REGISTRY, hist).alarms == []


def test_l3_alarms_on_goodhart_drift():
    hist = _history("null_rate_lt_2pct", n=100, aligned=False)
    result = audit_proxies(REGISTRY, hist)
    assert len(result.alarms) == 1
    assert result.alarms[0].proxy_id == "null_rate_lt_2pct"
    assert "drifting" in result.alarms[0].verdict


# --- Orchestration --------------------------------------------------------

def test_pipeline_blocks_at_l1_and_skips_rest():
    bad = make_batch()
    bad.loc[0, "score"] = 2.0
    report = run_pipeline(bad, reference=make_batch(), registry_path=REGISTRY)
    assert not report.integrity.passed
    assert report.observation is None  # short-circuited
    assert "BLOCKED at L1" in report.headline


def _healthy_history_all_proxies(n: int = 100) -> pd.DataFrame:
    """Aligned, fully-covered history for every registered proxy, direction-aware."""
    rng = np.random.default_rng(7)
    specs = [
        ("null_rate_lt_2pct", ">=", 0.85),
        ("dup_rate_lt_1pct", ">=", 0.95),
        ("score_in_range", "<=", 0.05),
    ]
    frames = []
    for pid, direction, target in specs:
        passed = rng.integers(0, 2, n).astype(bool)
        if direction == ">=":
            metric = np.where(passed, target + 0.05, target - 0.05)
        else:  # lower-is-better: passing -> below the line (meets the objective)
            metric = np.where(passed, target - 0.02, target + 0.05)
        frames.append(
            pd.DataFrame(
                {
                    "proxy_id": pid,
                    "proxy_passed": passed,
                    "true_metric": metric + rng.normal(0, 0.005, n),
                    "target_value": target,
                    "target_direction": direction,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def test_pipeline_full_run_healthy():
    ref = make_batch(seed=1)
    cur = make_batch(seed=2)
    hist = _healthy_history_all_proxies()
    report = run_pipeline(cur, reference=ref, history=hist, registry_path=REGISTRY)
    assert report.integrity.passed
    assert report.observation is not None
    assert report.alignment.alarms == []
    assert report.alignment.fully_covered          # every proxy had enough history
    assert "tracking their objectives" in report.headline


def test_headline_does_not_claim_unrun_checks(tmp_path):
    # No history and an unreadable registry: the headline must say what was NOT
    # checked, never imply a clean bill (no false green).
    report = run_pipeline(make_batch(), registry_path=tmp_path / "missing.yaml")
    assert report.integrity.passed
    assert "not audited" in report.headline
    assert "reviews not checked" in report.headline
    assert "full audit coverage" not in report.headline


def test_pipeline_headline_flags_proxy_drift():
    ref = make_batch(seed=1)
    cur = make_batch(seed=2)
    hist = _history("null_rate_lt_2pct", n=100, aligned=False)
    report = run_pipeline(cur, reference=ref, history=hist, registry_path=REGISTRY)
    assert report.integrity.passed
    assert "drifting" in report.headline


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
