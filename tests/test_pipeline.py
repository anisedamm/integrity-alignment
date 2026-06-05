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
    registry_target,
    reviews_overdue,
    registry_l1_mismatches,
    load_registry,
)

REGISTRY = Path(__file__).resolve().parents[1] / "proxy_registry.yaml"
SOURCE_REGISTRY = Path(__file__).resolve().parents[1] / "trusted_source_registry.yaml"
PROXY_IDS = ["null_rate_lt_2pct", "score_in_range", "dup_rate_lt_1pct"]


def make_provenance(**overrides) -> dict:
    """A clean batch-level provenance block for a public source (passes P1)."""
    block = {
        "record_id": "batch-001",
        "source_id": "ingest-a",
        "acquisition_method": "internal",
        "access_class": "public",
        "license": "proprietary",
        "authorization_ref": "n/a",
        "consent_ref": "n/a",
        "acquired_at": "2026-06-01T00:00:00Z",
        "integrity_digest": "sha256:abc",
        "provenance_signature": "sig:ok",
    }
    block.update(overrides)
    return block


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


def test_l2_ignores_identifier_columns():
    # user_id is numeric but is a key: drift on it is meaningless, so it is not
    # monitored, while real features still are.
    obs = observe(make_batch(seed=1), make_batch(seed=1))
    assert "user_id" not in obs.psi_by_column
    assert "score" in obs.psi_by_column
    assert "user_id" in obs.profile  # still described, just not drift-checked


def test_l2_feature_cols_allowlist_overrides_default():
    obs = observe(make_batch(seed=1), make_batch(seed=1), feature_cols=["user_id"])
    assert "user_id" in obs.psi_by_column  # explicit allow-list wins
    assert "score" not in obs.psi_by_column


# --- L3 Alignment ---------------------------------------------------------

def _proxy_meta(proxy_id: str) -> tuple[float, str]:
    proxy = next(p for p in load_registry(REGISTRY) if p["id"] == proxy_id)
    return float(proxy["target_value"]), proxy.get("target_direction", ">=")


def _aligned_history(proxy_id: str, n: int = 60, aligned: bool = True, seed: int = 0):
    """History honouring a proxy's own target and direction from the registry."""
    target, direction = _proxy_meta(proxy_id)
    rng = np.random.default_rng(seed)
    passed = rng.integers(0, 2, n).astype(bool)
    if direction == "<=":  # lower is better
        good, bad = target - 0.03, target + 0.10
    else:  # higher is better
        good, bad = target + 0.05, target - 0.10
    if aligned:
        true_metric = np.where(passed, good, bad) + rng.normal(0, 0.005, n)
    else:  # green regardless, objective missed (Goodhart)
        passed[:] = True
        true_metric = np.full(n, bad) + rng.normal(0, 0.005, n)
    return pd.DataFrame(
        {
            "proxy_id": proxy_id,
            "proxy_passed": passed,
            "true_metric": true_metric,
            "target_value": target,
        }
    )


def _full_history(aligned: bool = True, n: int = 60) -> pd.DataFrame:
    """Aligned history for *every* registered proxy (full audit coverage)."""
    return pd.concat(
        [_aligned_history(p, n=n, aligned=aligned, seed=i) for i, p in enumerate(PROXY_IDS)],
        ignore_index=True,
    )


def test_l3_no_alarm_when_proxy_tracks_objective():
    hist = _aligned_history("null_rate_lt_2pct", n=100, aligned=True)
    assert audit_proxies(REGISTRY, hist) == []


def test_l3_alarms_on_goodhart_drift():
    hist = _aligned_history("null_rate_lt_2pct", n=100, aligned=False)
    alarms = audit_proxies(REGISTRY, hist)
    assert len(alarms) == 1
    assert alarms[0].proxy_id == "null_rate_lt_2pct"
    assert "drifting" in alarms[0].verdict


def test_l3_no_false_alarm_when_objective_consistently_met():
    # Regression: a proxy that is green AND meets its objective on every batch
    # (the ideal steady state) must NOT be flagged as drifting. Earlier the
    # correlation collapsed to 0 on this constant data and raised a false alarm.
    n = 60
    hist = pd.DataFrame(
        {
            "proxy_id": "null_rate_lt_2pct",
            "proxy_passed": True,
            "true_metric": 0.90,  # always above the 0.85 target
            "target_value": 0.85,
        },
        index=range(n),
    )
    assert audit_proxies(REGISTRY, hist) == []


def test_l3_no_false_alarm_when_objective_met_regardless_of_pass():
    # Passing varies but the objective is always met -> healthy, not drift.
    n = 60
    hist = pd.DataFrame(
        {
            "proxy_id": "null_rate_lt_2pct",
            "proxy_passed": np.array([True, False] * (n // 2)),
            "true_metric": 0.90,
            "target_value": 0.85,
        }
    )
    assert audit_proxies(REGISTRY, hist) == []


def test_l3_fallback_path_respects_direction(tmp_path):
    # Regression: a "<=" proxy WITHOUT a registry target_value uses the per-row
    # history fallback, which must still honour direction. Aligned data
    # (passing -> low error) must not alarm; a hardcoded >= would invert it.
    reg = tmp_path / "reg.yaml"
    reg.write_text(
        "proxies:\n"
        "  - id: ece\n"
        "    stands_for: calibration error\n"
        "    target_direction: '<='\n"  # note: no target_value -> fallback
    )
    n = 60
    passed = np.array([True, False] * (n // 2))
    true_metric = np.where(passed, 0.02, 0.20)  # passing -> low error (good)
    hist = pd.DataFrame(
        {
            "proxy_id": "ece",
            "proxy_passed": passed,
            "true_metric": true_metric,
            "target_value": 0.05,
        }
    )
    assert audit_proxies(reg, hist) == []


def test_l3_respects_lower_is_better_direction():
    # score_in_range stands for ECE <= 0.05: a *low* metric is good. Aligned
    # data (passing -> low error) must not alarm...
    good = _aligned_history("score_in_range", aligned=True)
    assert audit_proxies(REGISTRY, good) == []
    # ...but if passing coincides with HIGH error, the proxy is misaligned.
    # A direction-naive (>=) auditor would wrongly call this healthy.
    bad = good.copy()
    bad["true_metric"] = np.where(bad["proxy_passed"], 0.20, 0.0)
    assert any(a.proxy_id == "score_in_range" for a in audit_proxies(REGISTRY, bad))


def test_l3_surfaces_unaudited_proxies():
    # History for one proxy only -> the other two are coverage blind spots.
    from integrity_pipeline import audit_alignment

    result = audit_alignment(REGISTRY, _aligned_history("null_rate_lt_2pct"))
    assert result.audited == ["null_rate_lt_2pct"]
    assert set(result.unaudited) == {"score_in_range", "dup_rate_lt_1pct"}


# --- L3 audit config from the registry (register the auditor's knobs) -------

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
    hist = _aligned_history("null_rate_lt_2pct", n=100, aligned=False)
    assert audit_proxies(REGISTRY, hist)  # registry/default config -> alarm
    permissive = AuditConfig(min_correlation=-1.0, max_green_target_gap=2.0)
    assert audit_proxies(REGISTRY, hist, config=permissive) == []


# --- Computed true_metric (verify alignment, don't stipulate it) ------------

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


def test_registry_target_is_single_source():
    # The target is declared once in the registry and read, never retyped.
    assert registry_target(REGISTRY, "null_rate_lt_2pct") == 0.85
    assert registry_target(REGISTRY, "score_in_range") == 0.05


def test_l3_audits_a_computed_metric_aligned():
    # Proxy passing <-> high realised recall: a measured, aligned relationship.
    batches = [
        (_scored_batch(200, recall_high=(i % 2 == 0), seed=i), i % 2 == 0)
        for i in range(40)
    ]
    hist = build_alignment_history(batches, "null_rate_lt_2pct", registry_path=REGISTRY)
    # true_metric is *computed* from labels+scores; target comes from the registry.
    assert hist["true_metric"].nunique() > 1
    assert hist["target_value"].iloc[0] == 0.85
    assert audit_proxies(REGISTRY, hist) == []


def test_l3_audits_a_computed_metric_goodhart():
    # Proxy always green, but computed recall is always far below target.
    batches = [
        (_scored_batch(200, recall_high=False, seed=i), True) for i in range(40)
    ]
    hist = build_alignment_history(batches, "null_rate_lt_2pct", registry_path=REGISTRY)
    alarms = audit_proxies(REGISTRY, hist)
    assert len(alarms) == 1
    assert alarms[0].proxy_id == "null_rate_lt_2pct"


def test_build_alignment_history_rejects_lower_is_better_proxy():
    # score_in_range is "<=" (lower better); recall is higher-better, so the
    # builder must refuse rather than silently produce an inverted audit.
    batch = _scored_batch(50, recall_high=True, seed=0)
    with pytest.raises(ValueError):
        build_alignment_history(
            [(batch, True)], "score_in_range", registry_path=REGISTRY
        )


def test_build_alignment_history_forwards_positive_label():
    # Non-'pos' label encodings work when `positive` is supplied.
    batch = pd.DataFrame({"label": [1, 1, 0], "score": [0.9, 0.8, 0.1]})
    hist = build_alignment_history(
        [(batch, True)], "null_rate_lt_2pct", registry_path=REGISTRY, positive=1
    )
    assert hist["true_metric"].iloc[0] == 1.0  # both positives recalled


def test_build_alignment_history_explicit_target_needs_no_registry(tmp_path):
    # Regression: supplying target_value explicitly must not force a registry
    # read, so a missing registry file is fine on this path.
    batch = _scored_batch(20, recall_high=True, seed=0)
    hist = build_alignment_history(
        [(batch, True)],
        "any_proxy",
        target_value=0.85,
        registry_path=tmp_path / "absent.yaml",
    )
    assert hist["target_value"].iloc[0] == 0.85


# --- Registry <-> code consistency ------------------------------------------

def test_registry_matches_l1_thresholds():
    # Every L1 calibrated threshold is registered, and every proxy maps back to
    # one with a matching value - the registry and the code cannot silently drift.
    assert registry_l1_mismatches(REGISTRY) == []


def test_registry_mismatch_is_detected(tmp_path):
    reg = tmp_path / "reg.yaml"
    reg.write_text(
        "proxies:\n"
        "  - id: null_rate_lt_2pct\n"
        "    threshold: 0.99\n"  # wrong value
    )
    problems = registry_l1_mismatches(reg)
    assert any("null_rate_lt_2pct" in p for p in problems)
    assert any("dup_rate_lt_1pct" in p for p in problems)  # missing entirely


def test_registry_mismatch_no_crash_on_missing_list_threshold(tmp_path):
    # Regression: a list-valued proxy (score_in_range) registered without a
    # threshold key must be REPORTED, not crash with list(None) -> TypeError.
    reg = tmp_path / "reg.yaml"
    reg.write_text(
        "proxies:\n"
        "  - id: score_in_range\n"
        "    stands_for: valid probabilities\n"  # no threshold key
    )
    problems = registry_l1_mismatches(reg)  # must not raise
    assert any("score_in_range" in p for p in problems)


# --- review_due enforcement (make provenance expire and be enforced) --------

def test_no_proxies_overdue_today():
    # Enforcement gate: this goes red the day any review_due lapses, forcing a
    # threshold to be re-justified or retired rather than silently trusted.
    overdue = reviews_overdue(REGISTRY)
    assert overdue == [], f"thresholds past review: {[str(o) for o in overdue]}"


def test_reviews_overdue_detects_lapsed_thresholds():
    # Far future: proxies, audit_config, AND provenance_audit_config are overdue.
    overdue = reviews_overdue(REGISTRY, as_of=date(2027, 1, 1))
    kinds = {o.kind for o in overdue}
    ids = {o.item_id for o in overdue}
    assert kinds == {"proxy", "audit_config", "provenance_audit_config"}
    assert "null_rate_lt_2pct" in ids        # a proxy
    assert "min_correlation" in ids          # an audit_config knob
    assert "similarity_high" in ids          # a provenance_audit_config knob
    assert all(o.days_overdue > 0 for o in overdue)


# --- Orchestration ----------------------------------------------------------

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
    report = run_pipeline(
        cur, reference=ref, history=_full_history(aligned=True), registry_path=REGISTRY
    )
    assert report.integrity.passed
    assert report.observation is not None
    assert report.alignment_alarms == []
    assert report.alignment.unaudited == []  # every proxy was back-tested
    assert report.overdue_reviews == []
    assert "tracking their objectives" in report.headline


def test_pipeline_headline_flags_proxy_drift():
    hist = pd.concat(
        [
            _aligned_history("null_rate_lt_2pct", aligned=False, seed=0),
            _aligned_history("score_in_range", aligned=True, seed=1),
            _aligned_history("dup_rate_lt_1pct", aligned=True, seed=2),
        ],
        ignore_index=True,
    )
    report = run_pipeline(
        make_batch(seed=2), reference=make_batch(seed=1), history=hist, registry_path=REGISTRY
    )
    assert report.integrity.passed
    assert "drifting" in report.headline


def test_pipeline_headline_flags_unaudited_proxies():
    # Only one proxy has history -> the headline must not read as fully healthy.
    report = run_pipeline(
        make_batch(seed=2),
        reference=make_batch(seed=1),
        history=_aligned_history("null_rate_lt_2pct"),
        registry_path=REGISTRY,
    )
    assert set(report.alignment.unaudited) == {"score_in_range", "dup_rate_lt_1pct"}
    assert "never back-tested" in report.headline


def test_pipeline_headline_flags_overdue_reviews():
    # No history needed: review enforcement runs once L1 passes.
    report = run_pipeline(
        make_batch(), registry_path=REGISTRY, review_as_of=date(2027, 1, 1)
    )
    assert report.integrity.passed
    assert report.overdue_reviews
    assert "past review" in report.headline


def test_pipeline_does_not_crash_when_registry_absent(tmp_path):
    # Regression: a missing registry (e.g. the relative default path from a
    # non-repo-root cwd) must not crash a run that passed L1; the review check
    # is skipped gracefully rather than raising FileNotFoundError.
    report = run_pipeline(make_batch(), registry_path=tmp_path / "absent.yaml")
    assert report.integrity.passed
    assert report.overdue_reviews == []
    assert "tracking their objectives" in report.headline


# --- P1 provenance gating, composed ahead of L1 -----------------------------

def test_pipeline_admits_clean_provenance_then_runs_l1():
    report = run_pipeline(
        make_batch(seed=2),
        reference=make_batch(seed=1),
        provenance=make_provenance(),
        source_registry_path=SOURCE_REGISTRY,
        registry_path=REGISTRY,
    )
    assert report.provenance.admits_all
    assert report.integrity is not None and report.integrity.passed
    assert report.observation is not None
    assert "PASSED P1+L1" in report.headline


def test_pipeline_blocks_at_p1_before_l1():
    report = run_pipeline(
        make_batch(),
        reference=make_batch(),
        provenance=make_provenance(source_id="unknown-src"),
        source_registry_path=SOURCE_REGISTRY,
        registry_path=REGISTRY,
    )
    assert not report.provenance.admits_all
    assert report.integrity is None  # short-circuited before L1
    assert report.observation is None
    assert "BLOCKED at P1" in report.headline


def test_pipeline_fails_closed_when_source_registry_absent(tmp_path):
    report = run_pipeline(
        make_batch(),
        provenance=make_provenance(),
        source_registry_path=tmp_path / "nope.yaml",
    )
    assert not report.provenance.admits_all
    assert report.provenance.unverifiable  # fail closed, never admitted
    assert report.integrity is None
    assert "BLOCKED at P1" in report.headline


def test_pipeline_without_provenance_is_unchanged():
    # No provenance -> P1 skipped, behaves exactly as before.
    report = run_pipeline(make_batch(seed=2), reference=make_batch(seed=1), registry_path=REGISTRY)
    assert report.provenance is None
    assert report.provenance_admitted
    assert report.integrity.passed


# --- system-level: governance across registries + end-to-end spine ----------

RIGHTS_REGISTRY = Path(__file__).resolve().parents[1] / "rights_registry.yaml"


def test_all_reviews_overdue_covers_three_registries():
    from integrity_pipeline import all_reviews_overdue

    assert all_reviews_overdue(REGISTRY, SOURCE_REGISTRY, RIGHTS_REGISTRY) == []
    overdue = all_reviews_overdue(
        REGISTRY, SOURCE_REGISTRY, RIGHTS_REGISTRY, as_of=date(2027, 1, 1)
    )
    kinds = {o.kind for o in overdue}
    assert {"proxy", "audit_config", "source", "grant"} <= kinds


def test_end_to_end_ingest_store_resweep_audit():
    # The keystone flow: ingest through run_pipeline (persisting identity to a
    # store), then re-gate on revocation and audit rights over the same store.
    from integrity_pipeline import (
        ProvenanceStore,
        resweep,
        audit_rights,
        RightsEvent,
        load_source_registry,
        Verdict,
    )

    store = ProvenanceStore()
    for i in range(6):
        run_pipeline(
            make_batch(),
            provenance=make_provenance(record_id=f"rec-{i}"),
            source_registry_path=SOURCE_REGISTRY,
            store=store,
        )
    assert len(store) == 6
    assert all(r.verdict is Verdict.PASS for r in store.all())

    # P3 audit over the store + takedown events surfaces drift.
    events = [RightsEvent("takedown", "2026-07-01", record_id=f"rec-{i}") for i in range(3)]
    audit = audit_rights(store, events, max_event_rate=0.1, min_history=5)
    assert audit.alarms and audit.alarms[0].subject == "ingest-a"

    # Revoking the source and re-sweeping flips every admitted record.
    reg = load_source_registry(SOURCE_REGISTRY)
    reg["ingest-a"] = {**reg["ingest-a"], "status": "revoked"}
    sweep = resweep(store, reg)
    assert len(sweep.revoked) == 6


def test_run_pipeline_enforces_use_jurisdiction():
    import pandas as pd

    batch = pd.DataFrame({"user_id": [1], "score": [0.5], "label": [1]})
    # ingest-a is cleared for US/EU only.
    blocked = run_pipeline(
        batch, provenance=make_provenance(record_id="r"),
        source_registry_path=SOURCE_REGISTRY, use_jurisdiction="JP",
    )
    assert not blocked.provenance.admits_all
    assert "BLOCKED at P1" in blocked.headline

    ok = run_pipeline(
        batch, provenance=make_provenance(record_id="r2"),
        source_registry_path=SOURCE_REGISTRY, use_jurisdiction="US",
    )
    assert ok.provenance.admits_all


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
