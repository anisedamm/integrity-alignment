"""Tests for the provenance store and the re-gating sweep (the spine)."""

from __future__ import annotations

from pathlib import Path

import pytest

from integrity_pipeline import (
    ProvenanceStore,
    gate_provenance,
    resweep,
    Verdict,
    load_source_registry,
)

REGISTRY_PATH = Path(__file__).resolve().parents[1] / "trusted_source_registry.yaml"


def make_block(record_id: str, **overrides) -> dict:
    block = {
        "record_id": record_id,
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


def fresh_registry() -> dict:
    return load_source_registry(REGISTRY_PATH)


def admitted_store(*blocks: dict) -> ProvenanceStore:
    registry = fresh_registry()
    store = ProvenanceStore()
    for b in blocks:
        store.add(b, gate_provenance(b, registry))
    return store


# --- store basics ---------------------------------------------------------

def test_store_add_get_len_contains():
    store = admitted_store(make_block("a"))
    assert len(store) == 1
    assert "a" in store
    assert store.get("a").verdict is Verdict.PASS
    assert store.get("missing") is None


def test_store_rejects_record_without_id():
    store = ProvenanceStore()
    block = make_block("x")
    del block["record_id"]
    result = gate_provenance(block, fresh_registry())  # UNVERIFIABLE, record_id None
    with pytest.raises(ValueError):
        store.add(block, result)


# --- re-gating (revocation propagation) -----------------------------------

def test_resweep_no_change_when_registry_unchanged():
    store = admitted_store(make_block("a"), make_block("b"))
    report = resweep(store, fresh_registry())
    assert report.changes == []
    assert report.headline == "re-gate: no change"


def test_resweep_flips_pass_to_blocked_when_source_revoked():
    store = admitted_store(make_block("a"))
    assert store.get("a").verdict is Verdict.PASS

    registry = fresh_registry()
    registry["ingest-a"] = {**registry["ingest-a"], "status": "revoked"}
    report = resweep(store, registry)

    assert store.get("a").verdict is Verdict.BLOCKED
    assert len(report.revoked) == 1
    assert report.revoked[0].record_id == "a"
    assert report.revoked[0].reason == "re-gated"


# --- taint propagation along lineage --------------------------------------

def test_resweep_taints_derivatives_of_a_revoked_record():
    # b is derived from a; c is derived from b. b and c have their OWN, still
    # valid source (ingest-b), so revoking a's source can only reach them via
    # lineage taint, never by direct re-gating.
    a = make_block("a")
    b = make_block("b", source_id="ingest-b", derived_from=["a"])
    c = make_block("c", source_id="ingest-b", derived_from=["b"])
    store = admitted_store(a, b, c)
    assert all(store.get(r).verdict is Verdict.PASS for r in ("a", "b", "c"))

    registry = fresh_registry()
    registry["ingest-a"] = {**registry["ingest-a"], "status": "revoked"}
    report = resweep(store, registry)

    assert store.get("a").verdict is Verdict.BLOCKED  # re-gated
    assert store.get("b").verdict is Verdict.BLOCKED  # tainted by a
    assert store.get("c").verdict is Verdict.BLOCKED  # tainted by b (transitive)
    reasons = {c.record_id: c.reason for c in report.changes}
    assert reasons["a"] == "re-gated"
    assert reasons["b"] == "tainted by a"
    assert reasons["c"] == "tainted by b"


def test_taint_is_idempotent_across_repeated_sweeps():
    # Regression: a tainted derivative with its own valid source must NOT silently
    # re-admit itself on the next sweep while its ancestor stays blocked.
    a = make_block("a")
    b = make_block("b", source_id="ingest-b", derived_from=["a"])
    c = make_block("c", source_id="ingest-b", derived_from=["b"])
    store = admitted_store(a, b, c)

    registry = fresh_registry()
    registry["ingest-a"] = {**registry["ingest-a"], "status": "revoked"}
    resweep(store, registry)
    assert all(store.get(r).verdict is Verdict.BLOCKED for r in ("a", "b", "c"))

    # Second sweep, same (revoked) registry: nothing should change, and the
    # derivatives must stay BLOCKED, not flip back to PASS.
    report2 = resweep(store, registry)
    assert report2.changes == []
    assert all(store.get(r).verdict is Verdict.BLOCKED for r in ("a", "b", "c"))


def test_taint_propagation_can_be_disabled():
    a = make_block("a")
    b = make_block("b", source_id="ingest-b", derived_from=["a"])  # own valid source
    store = admitted_store(a, b)

    registry = fresh_registry()
    registry["ingest-a"] = {**registry["ingest-a"], "status": "revoked"}
    resweep(store, registry, propagate_taint=False)

    assert store.get("a").verdict is Verdict.BLOCKED
    assert store.get("b").verdict is Verdict.PASS  # not propagated


def test_store_dependents_lookup():
    store = admitted_store(make_block("a"), make_block("b", derived_from=["a"]))
    assert store.dependents("a") == ["b"]
    assert store.dependents("b") == []


# --- persistence ----------------------------------------------------------

def test_store_save_and_load_roundtrip(tmp_path):
    store = admitted_store(make_block("a"), make_block("b", license="GPL-3.0"))
    path = tmp_path / "store.json"
    store.save(path)

    reloaded = ProvenanceStore.load(path)
    assert len(reloaded) == 2
    assert reloaded.get("a").verdict is Verdict.PASS
    assert reloaded.get("b").verdict is Verdict.BLOCKED  # bad license persisted

    # A reloaded store re-gates identically to the original.
    report = resweep(reloaded, fresh_registry())
    assert report.changes == []
