"""Tests for information expansion - building new knowledge on cleared inputs."""

from __future__ import annotations

from pathlib import Path

import pytest

from integrity_pipeline import (
    derive_provenance,
    gate_provenance,
    Verdict,
    load_source_registry,
    ProvenanceStore,
)

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = load_source_registry(ROOT / "trusted_source_registry.yaml")
DERIVED_KEY = "derived-secret"


def public_parent(record_id: str) -> dict:
    return {
        "record_id": record_id,
        "source_id": "ingest-a",
        "acquisition_method": "internal",
        "access_class": "public",
        "license": "proprietary",
        "authorization_ref": "n/a",
        "consent_ref": "n/a",
        "acquired_at": "2026-06-01T00:00:00Z",
        "integrity_digest": "sha256:p",
        "provenance_signature": "sig:ok",
    }


def test_new_work_built_on_cleared_public_inputs_is_admitted():
    parents = [public_parent("p1"), public_parent("p2")]
    derived = derive_provenance(
        parents,
        record_id="theory-1",
        source_id="internal-derived",
        integrity_digest="sha256:new",
        attribution=["p1", "p2"],
        key=DERIVED_KEY,
    )
    result = gate_provenance(derived, REGISTRY)
    assert result.verdict is Verdict.PASS          # building on prior work is allowed
    assert derived["derived_from"] == ["p1", "p2"]  # lineage recorded
    assert derived["record_id"] == "theory-1"       # new work, its own identity


def test_derived_work_is_itself_protected_and_can_be_built_on_further():
    store = ProvenanceStore()
    d1 = derive_provenance(
        [public_parent("p1")],
        record_id="framework-1",
        source_id="internal-derived",
        integrity_digest="sha256:f1",
        attribution=["p1"],
        key=DERIVED_KEY,
    )
    r1 = gate_provenance(d1, REGISTRY)
    store.add(d1, r1)
    assert store.get("framework-1").ever_admitted  # the new knowledge is protected

    # A framework can be built on a framework - knowledge compounds.
    d2 = derive_provenance(
        [d1],
        record_id="framework-2",
        source_id="internal-derived",
        integrity_digest="sha256:f2",
        attribution=["framework-1"],
        key=DERIVED_KEY,
    )
    assert gate_provenance(d2, REGISTRY).verdict is Verdict.PASS
    assert d2["derived_from"] == ["framework-1"]


def test_derivation_inherits_most_restrictive_access():
    restricted_parent = {**public_parent("rp"), "access_class": "restricted"}
    derived = derive_provenance(
        [public_parent("p1"), restricted_parent],
        record_id="d",
        source_id="internal-derived",
        integrity_digest="sha256:x",
        attribution=["p1", "rp"],
    )
    # You can still develop it, but it carries forward the strictest protection.
    assert derived["access_class"] == "restricted"


def test_building_on_prior_work_requires_acknowledgement():
    with pytest.raises(ValueError):
        derive_provenance(
            [public_parent("p1")],
            record_id="d",
            source_id="internal-derived",
            integrity_digest="sha256:x",
            attribution=[],  # built on prior work but acknowledges nothing
        )


def test_original_work_with_no_parents_needs_no_attribution():
    original = derive_provenance(
        [],
        record_id="original-1",
        source_id="internal-derived",
        integrity_digest="sha256:orig",
        attribution=[],
        key=DERIVED_KEY,
    )
    assert original["derived_from"] == []
    assert gate_provenance(original, REGISTRY).verdict is Verdict.PASS
