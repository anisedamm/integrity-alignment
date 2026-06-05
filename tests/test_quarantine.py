"""Tests for the quarantine + adjudication workflow."""

from __future__ import annotations

from pathlib import Path

import pytest

from integrity_pipeline import (
    Quarantine,
    ProvenanceStore,
    gate_provenance,
    load_source_registry,
    run_pipeline,
    Verdict,
)

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = load_source_registry(ROOT / "trusted_source_registry.yaml")


def make_block(record_id="r-1", **overrides):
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


def test_admitted_record_is_rejected_from_quarantine():
    q = Quarantine()
    block = make_block()
    with pytest.raises(ValueError):
        q.add(block, gate_provenance(block, REGISTRY))  # PASS - does not belong


def test_blocked_and_unverifiable_records_are_held():
    q = Quarantine()
    blocked = make_block("bad", license="GPL-3.0")
    q.add(blocked, gate_provenance(blocked, REGISTRY))
    incomplete = {"record_id": "miss"}
    q.add(incomplete, gate_provenance(incomplete, REGISTRY))
    assert len(q.pending()) == 2
    assert {i.verdict for i in q.pending()} == {Verdict.BLOCKED, Verdict.UNVERIFIABLE}


def test_backfill_corrected_provenance_leaves_queue_and_enters_store():
    q = Quarantine()
    store = ProvenanceStore()
    bad = make_block("rec", license="GPL-3.0")  # BLOCKED: license not permitted
    key = q.add(bad, gate_provenance(bad, REGISTRY))
    fixed = make_block("rec", license="proprietary")  # corrected
    result = q.backfill(key, fixed, REGISTRY, store=store)
    assert result.verdict is Verdict.PASS
    assert q.get(key).status == "backfilled"
    assert q.pending() == []
    assert "rec" in store


def test_backfill_still_bad_stays_pending_with_new_reasons():
    q = Quarantine()
    bad = make_block("rec", license="GPL-3.0")
    key = q.add(bad, gate_provenance(bad, REGISTRY))
    still_bad = make_block("rec", license="MIT")  # still not permitted
    result = q.backfill(key, still_bad, REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert q.get(key).status == "pending"
    assert q.get(key) in q.pending()


def test_purge_keeps_a_stub_and_escalate_records_status():
    q = Quarantine()
    a = make_block("a", license="GPL-3.0")
    b = make_block("b", license="GPL-3.0")
    ka = q.add(a, gate_provenance(a, REGISTRY))
    kb = q.add(b, gate_provenance(b, REGISTRY))
    q.purge(ka)
    q.escalate(kb)
    assert q.get(ka).status == "purged"
    assert q.get(ka).block == {"record_id": "a", "_purged": True}
    assert q.get(kb).status == "escalated"
    assert q.pending() == []  # neither is pending anymore


def test_keyless_record_still_quarantined():
    q = Quarantine()
    incomplete = {"license": "proprietary"}  # no record_id -> UNVERIFIABLE
    key = q.add(incomplete, gate_provenance(incomplete, REGISTRY))
    assert key.startswith("_anon-")
    assert q.get(key).record_id is None


def test_save_and_load_roundtrip(tmp_path):
    q = Quarantine()
    bad = make_block("rec", license="GPL-3.0")
    q.add(bad, gate_provenance(bad, REGISTRY))
    path = tmp_path / "q.json"
    q.save(path)
    reloaded = Quarantine.load(path)
    assert len(reloaded) == 1
    assert reloaded.get("rec").verdict is Verdict.BLOCKED


def test_run_pipeline_routes_non_admitted_to_quarantine():
    import pandas as pd

    q = Quarantine()
    batch = pd.DataFrame({"user_id": [1], "score": [0.5], "label": [1]})
    run_pipeline(
        batch,
        provenance=make_block("rec", license="GPL-3.0"),  # BLOCKED at P1
        source_registry_path=ROOT / "trusted_source_registry.yaml",
        quarantine=q,
    )
    assert len(q.pending()) == 1
    assert q.pending()[0].record_id == "rec"
