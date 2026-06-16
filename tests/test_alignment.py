"""Tests for the closed proxy-regress gaps: registered audit config, computed
objective, enforced reviews, direction-aware alignment, multi-collaborator rule."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from integrity_pipeline import (
    AuditConfig,
    audit_proxies,
    build_alignment_history,
    recall_at_threshold,
    registry_l1_mismatches,
    reviews_overdue,
    under_attributed,
)

REGISTRY = Path(__file__).resolve().parents[1] / "proxy_registry.yaml"


def _history(proxy_id, *, direction=">=", target=0.85, n=60, aligned=True, drift=False):
    rng = np.random.default_rng(1)
    passed = rng.integers(0, 2, n).astype(bool)
    if drift:                       # green always, objective never met (Goodhart)
        passed[:] = True
        metric = np.full(n, target + (0.1 if direction == "<=" else -0.1))
    elif direction == ">=":
        metric = np.where(passed, target + 0.05, target - 0.05)
    else:                            # lower-is-better: passing meets (goes below)
        metric = np.where(passed, target - 0.02, target + 0.05)
    return pd.DataFrame(
        {
            "proxy_id": proxy_id,
            "proxy_passed": passed,
            "true_metric": metric + rng.normal(0, 0.005, n),
            "target_value": target,
            "target_direction": direction,
        }
    )


# --- Gap 1: the audit thresholds are registered, and actually wired ---------

def test_audit_config_loads_from_registry():
    cfg = AuditConfig.from_registry(REGISTRY)
    assert cfg.min_correlation == 0.3
    assert cfg.max_green_target_gap == 0.2
    assert cfg.min_history == 30


def test_explicit_config_overrides_and_suppresses_alarm():
    hist = _history("null_rate_lt_2pct", drift=True)
    assert audit_proxies(REGISTRY, hist).alarms            # default config: drift alarm
    permissive = AuditConfig(min_correlation=-1.0, max_green_target_gap=1.1, min_history=10)
    assert audit_proxies(REGISTRY, hist, config=permissive).alarms == []


# --- Gap 2: the objective is computed, not stipulated -----------------------

def test_recall_at_threshold_is_computed_correctly():
    df = pd.DataFrame({"label": ["pos", "pos", "neg", "neg"], "score": [0.9, 0.4, 0.8, 0.1]})
    assert recall_at_threshold(df, decision_threshold=0.5) == 0.5  # 1 of 2 positives caught


def test_build_alignment_history_computes_recall():
    good = pd.DataFrame({"label": ["pos", "pos"], "score": [0.9, 0.8]})   # recall 1.0
    bad = pd.DataFrame({"label": ["pos", "pos"], "score": [0.1, 0.2]})    # recall 0.0
    hist = build_alignment_history(
        [(good, True), (bad, False)], proxy_id="p", target_value=0.85
    )
    assert list(hist["true_metric"]) == [1.0, 0.0]


def test_build_alignment_history_refuses_lower_is_better():
    df = pd.DataFrame({"label": ["pos"], "score": [0.9]})
    with pytest.raises(ValueError):
        build_alignment_history([(df, True)], proxy_id="ece", target_value=0.05,
                                target_direction="<=")


# --- Direction-aware alignment ---------------------------------------------

def test_lower_is_better_objective_judged_correctly():
    # A healthy lower-is-better proxy must NOT alarm; a direction-blind audit would.
    hist = _history("score_in_range", direction="<=", target=0.05, aligned=True)
    assert audit_proxies(REGISTRY, hist).alarms == []


# --- Coverage: un-audited proxies surface ----------------------------------

def test_unaudited_proxies_are_reported():
    hist = _history("null_rate_lt_2pct", n=60)     # only one proxy has history
    result = audit_proxies(REGISTRY, hist)
    assert result.n_proxies == 3
    assert set(result.unaudited) == {"dup_rate_lt_1pct", "score_in_range"}
    assert not result.fully_covered


def test_too_little_history_is_unaudited_not_passed():
    hist = _history("null_rate_lt_2pct", n=5)       # below min_history
    result = audit_proxies(REGISTRY, hist)
    assert "null_rate_lt_2pct" in result.unaudited
    assert result.alarms == []


# --- Gap 3: reviews are enforced -------------------------------------------

def test_no_reviews_overdue_today():
    assert reviews_overdue(REGISTRY, as_of=date(2026, 6, 16)) == []


def test_all_reviews_overdue_in_the_future():
    lapses = reviews_overdue(REGISTRY, as_of=date(2027, 1, 1))
    ids = {l.entry_id for l in lapses}
    assert {"null_rate_lt_2pct", "audit_config", "authorship_audit_config"} <= ids
    assert all(l.days_overdue > 0 for l in lapses)


# --- Multi-collaborator: the two-person rule -------------------------------

def test_registry_meets_its_attribution_requirements():
    assert under_attributed(REGISTRY) == []         # audit/authorship blocks name two


def test_two_person_rule_flags_a_solo_signed_sensitive_entry(tmp_path):
    reg = tmp_path / "r.yaml"
    reg.write_text(
        "proxies: []\n"
        "audit_config:\n"
        "  min_correlation: 0.3\n"
        "  requires_two_person: true\n"
        "  set_by: [solo]\n"
        "  review_due: '2099-01-01'\n"
    )
    gaps = under_attributed(reg)
    assert len(gaps) == 1 and gaps[0].entry_id == "audit_config"


# --- Registry-vs-code drift ------------------------------------------------

def test_registry_matches_l1_code_contract():
    assert registry_l1_mismatches(REGISTRY) == []

def test_list_valued_proxy_missing_threshold_does_not_crash(tmp_path):
    # Regression: list(None) used to raise when score_in_range lacked a threshold.
    reg = tmp_path / "r.yaml"
    reg.write_text("proxies:\n  - id: score_in_range\n    stands_for: x\n")
    out = registry_l1_mismatches(reg)
    assert any("score_in_range" in m for m in out)   # reported, not crashed


def test_audit_config_null_value_falls_back_to_default(tmp_path):
    # Regression: float(None) used to crash on an explicit null in the registry.
    reg = tmp_path / "r.yaml"
    reg.write_text("audit_config:\n  min_correlation: null\n  min_history: 30\n")
    cfg = AuditConfig.from_registry(reg)
    assert cfg.min_correlation == 0.3 and cfg.min_history == 30


def test_registry_l1_drift_is_detected(tmp_path):
    reg = tmp_path / "r.yaml"
    reg.write_text(
        "proxies:\n"
        "  - id: null_rate_lt_2pct\n"
        "    stands_for: x\n"
        "    threshold: 0.99\n"          # drifted from code's 0.02
    )
    assert any("null_rate_lt_2pct" in m for m in registry_l1_mismatches(reg))
