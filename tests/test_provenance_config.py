"""Tests for the registered P2/P3 thresholds (provenance_audit_config)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from integrity_pipeline import (
    ProvenanceAuditConfig,
    observe_originality,
    audit_rights,
    reviews_overdue,
    ProvenanceStore,
    gate_provenance,
    load_source_registry,
    RightsEvent,
)

ROOT = Path(__file__).resolve().parents[1]
PROXY_REGISTRY = ROOT / "proxy_registry.yaml"
SOURCE_REGISTRY = ROOT / "trusted_source_registry.yaml"


def test_config_loads_registered_values():
    cfg = ProvenanceAuditConfig.from_registry(PROXY_REGISTRY)
    assert cfg.similarity_high == 0.3
    assert cfg.ack_high == 0.5
    assert cfg.max_event_rate == 0.1
    assert cfg.min_history == 20


def test_missing_block_falls_back_to_defaults():
    cfg = ProvenanceAuditConfig.from_data({})
    assert cfg.similarity_high == 0.3 and cfg.min_history == 20


def test_explicit_null_value_falls_back_to_default_not_crash():
    cfg = ProvenanceAuditConfig.from_data(
        {"provenance_audit_config": {"similarity_high": {"value": None}}}
    )
    assert cfg.similarity_high == 0.3  # default, not a TypeError


def test_provenance_thresholds_are_review_enforced():
    # The new block is governed exactly like proxies/audit_config.
    overdue = reviews_overdue(PROXY_REGISTRY, as_of=date(2027, 1, 1))
    kinds = {o.kind for o in overdue}
    assert "provenance_audit_config" in kinds
    ids = {o.item_id for o in overdue}
    assert {"similarity_high", "ack_high", "max_event_rate", "min_history"} <= ids
    # And nothing is overdue today.
    assert reviews_overdue(PROXY_REGISTRY) == []


def test_p2_honors_injected_config():
    corpus = {"src": "the quick brown fox jumps over the lazy dog by the river"}
    # A stricter similarity_high means a partial overlap no longer "matches".
    strict = ProvenanceAuditConfig(similarity_high=0.99)
    obs = observe_originality("the quick brown fox went home", corpus, config=strict)
    assert obs.matched_sources == []


def test_p3_honors_injected_config():
    store = ProvenanceStore()
    reg = load_source_registry(SOURCE_REGISTRY)
    for i in range(10):
        b = {
            "record_id": f"r-{i}", "source_id": "ingest-a", "acquisition_method": "internal",
            "access_class": "public", "license": "proprietary", "authorization_ref": "n/a",
            "consent_ref": "n/a", "acquired_at": "2026-06-01T00:00:00Z",
            "integrity_digest": "sha256:abc", "provenance_signature": "x",
        }
        store.add(b, gate_provenance(b, reg))
    events = [RightsEvent("takedown", "2026-07-01", record_id=f"r-{i}") for i in range(2)]
    # rate is 0.2; a tolerant config (max 0.5) passes, a strict one (0.1) alarms.
    tolerant = ProvenanceAuditConfig(max_event_rate=0.5, min_history=5)
    strict = ProvenanceAuditConfig(max_event_rate=0.1, min_history=5)
    assert audit_rights(store, events, config=tolerant).alarms == []
    assert audit_rights(store, events, config=strict).alarms
