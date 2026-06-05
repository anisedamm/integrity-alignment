"""End-to-end test exercising all three layers on synthetic data."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from integrity_pipeline import (
    gate,
    observe,
    audit_proxies,
    run_pipeline,
    AuditConfig,
    recall_at_threshold,
    build_alignment_history,
    reviews_overdue,
)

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
    assert audit_proxies(REGISTRY, hist) == []


def test_l3_alarms_on_goodhart_drift():
    hist = _history("null_rate_lt_2pct", n=100, aligned=False)
    alarms = audit_proxies(REGISTRY, hist)
    assert len(alarms) == 1
    assert alarms[0].proxy_id == "null_rate_lt_2pct"
    assert "drifting" in alarms[0].verdict


# --- Orchestration --------------------------------------------------------

def test_pipeline_blocks_at_l1_and_skips_rest():
    bad = make_batch()
    bad.loc[0, "score"] = 2.0
    report = run_pipeline(bad, reference=make_batch(), registry_path=REGISTRY)
    assert not report.integrity.passed
    assert report.observation is None  # short-circuited
    assert "BLOCKED at L1" in report.headline


def test_pipeline_full_run_healthy():
    ref = make_batch(seed=1)
    cur = make_batch(seed=2)
    hist = _history("null_rate_lt_2pct", n=100, aligned=True)
    report = run_pipeline(cur, reference=ref, history=hist, registry_path=REGISTRY)
    assert report.integrity.passed
    assert report.observation is not None
    assert report.alignment_alarms == []
    assert "tracking their objectives" in report.headline


def test_pipeline_headline_flags_proxy_drift():
    ref = make_batch(seed=1)
    cur = make_batch(seed=2)
    hist = _history("null_rate_lt_2pct", n=100, aligned=False)
    report = run_pipeline(cur, reference=ref, history=hist, registry_path=REGISTRY)
    assert report.integrity.passed
    assert "drifting" in report.headline


# --- L3 audit config from the registry (#1: register the auditor's knobs) ---

def test_audit_config_loaded_from_registry():
    cfg = AuditConfig.from_registry(REGISTRY)
    assert cfg.min_correlation == 0.3
    assert cfg.max_green_target_gap == 0.2
    assert cfg.min_history == 30


def test_audit_config_falls_back_to_defaults(tmp_path):
    # A registry with proxies but no audit_config block -> module defaults.
    reg = tmp_path / "reg.yaml"
    reg.write_text("proxies: []\n")
    cfg = AuditConfig.from_registry(reg)
    assert (cfg.min_correlation, cfg.max_green_target_gap, cfg.min_history) == (
        0.3,
        0.2,
        30,
    )


def test_audit_uses_supplied_config_not_just_defaults():
    # Goodhart data alarms under the registry config; a permissive config must
    # suppress it - proving the auditor's thresholds are actually wired through.
    hist = _history("null_rate_lt_2pct", n=100, aligned=False)
    assert audit_proxies(REGISTRY, hist)  # registry/default config -> alarm
    permissive = AuditConfig(min_correlation=-1.0, max_green_target_gap=2.0)
    assert audit_proxies(REGISTRY, hist, config=permissive) == []


# --- Computed true_metric (#2: verify alignment, don't stipulate it) --------

def test_recall_at_threshold_is_computed_correctly():
    labels = ["pos", "pos", "neg", "neg"]
    scores = [0.9, 0.1, 0.2, 0.8]  # one of two positives clears 0.5 -> recall 0.5
    assert recall_at_threshold(labels, scores, decision_threshold=0.5) == 0.5


def test_recall_zero_when_no_positives():
    assert recall_at_threshold(["neg", "neg"], [0.9, 0.9]) == 0.0


def _scored_batch(n: int, recall_high: bool, seed: int) -> pd.DataFrame:
    """A batch whose realised recall is controlled via the positives' scores."""
    rng = np.random.default_rng(seed)
    label = rng.choice(["pos", "neg"], n)
    score = rng.uniform(0, 1, n)
    pos = label == "pos"
    score[pos] = (
        rng.uniform(0.6, 1.0, pos.sum())  # cleared 0.5 -> recalled
        if recall_high
        else rng.uniform(0.0, 0.4, pos.sum())  # below 0.5 -> missed
    )
    return pd.DataFrame({"label": label, "score": score})


def test_l3_audits_a_computed_metric_aligned():
    # Proxy passing <-> high realised recall: a measured, aligned relationship.
    batches = [
        (_scored_batch(200, recall_high=(i % 2 == 0), seed=i), i % 2 == 0)
        for i in range(40)
    ]
    hist = build_alignment_history(batches, "null_rate_lt_2pct", target_value=0.85)
    # true_metric here is *computed* from labels+scores, not typed in.
    assert hist["true_metric"].nunique() > 1
    assert audit_proxies(REGISTRY, hist) == []


def test_l3_audits_a_computed_metric_goodhart():
    # Proxy always green, but computed recall is always far below target.
    batches = [
        (_scored_batch(200, recall_high=False, seed=i), True) for i in range(40)
    ]
    hist = build_alignment_history(batches, "null_rate_lt_2pct", target_value=0.85)
    alarms = audit_proxies(REGISTRY, hist)
    assert len(alarms) == 1
    assert alarms[0].proxy_id == "null_rate_lt_2pct"


# --- review_due enforcement (#3: make provenance expire and be enforced) ----

def test_no_proxies_overdue_today():
    # Enforcement gate: this goes red the day any review_due lapses, forcing a
    # threshold to be re-justified or retired rather than silently trusted.
    overdue = reviews_overdue(REGISTRY)
    assert overdue == [], f"thresholds past review: {[str(o) for o in overdue]}"


def test_reviews_overdue_detects_lapsed_thresholds():
    # Far future: every proxy *and* every audit_config threshold is overdue.
    overdue = reviews_overdue(REGISTRY, as_of=date(2027, 1, 1))
    kinds = {o.kind for o in overdue}
    ids = {o.item_id for o in overdue}
    assert kinds == {"proxy", "audit_config"}
    assert "null_rate_lt_2pct" in ids        # a proxy
    assert "min_correlation" in ids          # an audit_config knob
    assert all(o.days_overdue > 0 for o in overdue)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
