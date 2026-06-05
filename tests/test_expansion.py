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
    StoredRecord,
    resweep,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE_REGISTRY = ROOT / "trusted_source_registry.yaml"
REGISTRY = load_source_registry(SOURCE_REGISTRY)


def public_parent(record_id: str, **overrides) -> dict:
    block = {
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
    block.update(overrides)
    return block


def test_new_work_built_on_cleared_public_inputs_is_admitted():
    derived = derive_provenance(
        [public_parent("p1"), public_parent("p2")],
        registry=REGISTRY,
        record_id="theory-1",
        source_id="internal-derived",
        integrity_digest="sha256:new",
        attribution=["p1", "p2"],
    )
    result = gate_provenance(derived, REGISTRY)
    assert result.verdict is Verdict.PASS          # building on prior work is allowed
    assert derived["derived_from"] == ["p1", "p2"]  # lineage recorded
    assert derived["record_id"] == "theory-1"       # new work, its own identity


def test_derived_work_is_itself_protected_and_can_be_built_on_further():
    store = ProvenanceStore()
    d1 = derive_provenance(
        [public_parent("p1")],
        registry=REGISTRY,
        record_id="framework-1",
        source_id="internal-derived",
        integrity_digest="sha256:f1",
        attribution=["p1"],
    )
    store.add(d1, gate_provenance(d1, REGISTRY))
    assert store.get("framework-1").ever_admitted  # the new knowledge is protected

    # A framework can be built on a framework - knowledge compounds.
    d2 = derive_provenance(
        [d1],
        registry=REGISTRY,
        record_id="framework-2",
        source_id="internal-derived",
        integrity_digest="sha256:f2",
        attribution=["framework-1"],
    )
    assert gate_provenance(d2, REGISTRY).verdict is Verdict.PASS
    assert d2["derived_from"] == ["framework-1"]


def test_original_work_with_no_parents_needs_no_attribution():
    original = derive_provenance(
        [],
        registry=REGISTRY,
        record_id="original-1",
        source_id="internal-derived",
        integrity_digest="sha256:orig",
        attribution=[],
    )
    assert original["derived_from"] == []
    assert gate_provenance(original, REGISTRY).verdict is Verdict.PASS


# --- anti-laundering: protection cannot be stripped by deriving ------------

def test_cannot_derive_from_an_uncleared_parent():
    blocked = public_parent("bp", license="GPL-3.0")  # gates BLOCKED
    with pytest.raises(ValueError, match="uncleared parent"):
        derive_provenance(
            [blocked], registry=REGISTRY, record_id="d",
            source_id="internal-derived", integrity_digest="sha256:x", attribution=["bp"],
        )


def test_cannot_derive_from_a_non_admitted_stored_record():
    stored_blocked = StoredRecord("sb", public_parent("sb"), Verdict.BLOCKED, ever_admitted=False)
    with pytest.raises(ValueError, match="non-admitted parent"):
        derive_provenance(
            [stored_blocked], registry=REGISTRY, record_id="d",
            source_id="internal-derived", integrity_digest="sha256:x", attribution=["sb"],
        )


def test_consent_obligation_is_inherited():
    # A cleared parent that carried consent (personal data) - the derivative may
    # not drop the consent obligation.
    consent_parent = StoredRecord(
        "cp", public_parent("cp", consent_ref="consent-7"), Verdict.PASS, ever_admitted=True
    )
    with pytest.raises(ValueError, match="consent"):
        derive_provenance(
            [consent_parent], registry=REGISTRY, record_id="d",
            source_id="internal-derived", integrity_digest="sha256:x", attribution=["cp"],
        )


def test_non_public_derivative_requires_authorization():
    restricted = StoredRecord(
        "rp", public_parent("rp", access_class="restricted"), Verdict.PASS, ever_admitted=True
    )
    # Without authorization the restricted derivative is refused...
    with pytest.raises(ValueError, match="authorization"):
        derive_provenance(
            [restricted], registry=REGISTRY, record_id="d",
            source_id="internal-derived", integrity_digest="sha256:x", attribution=["rp"],
        )
    # ...with it, the work proceeds, inheriting the strictest access class.
    derived = derive_provenance(
        [public_parent("p1"), restricted], registry=REGISTRY, record_id="d",
        source_id="internal-derived", integrity_digest="sha256:x",
        attribution=["p1", "rp"], authorization_ref="contract-1",
    )
    assert derived["access_class"] == "restricted"  # most-restrictive-wins


def test_attribution_must_acknowledge_every_parent():
    with pytest.raises(ValueError, match="acknowledge every parent"):
        derive_provenance(
            [public_parent("p1")], registry=REGISTRY, record_id="d",
            source_id="internal-derived", integrity_digest="sha256:x",
            attribution=["something-unrelated"],
        )


def test_derivation_inherits_strictest_license():
    derived = derive_provenance(
        [public_parent("p1", license="CC-BY-4.0")], registry=REGISTRY, record_id="d",
        source_id="internal-derived", integrity_digest="sha256:x", attribution=["p1"],
    )
    assert derived["license"] == "CC-BY-4.0"


def test_derivation_cannot_relicense_more_permissively():
    with pytest.raises(ValueError, match="more permissive"):
        derive_provenance(
            [public_parent("p1")], registry=REGISTRY, record_id="d",  # parent is proprietary
            source_id="internal-derived", integrity_digest="sha256:x",
            attribution=["p1"], license="CC-BY-4.0",
        )


def test_revoking_a_parent_taints_the_derivative_end_to_end():
    store = ProvenanceStore()
    p1 = public_parent("p1")
    store.add(p1, gate_provenance(p1, REGISTRY))
    d = derive_provenance(
        [p1], registry=REGISTRY, record_id="d1", source_id="internal-derived",
        integrity_digest="sha256:n", attribution=["p1"],
    )
    store.add(d, gate_provenance(d, REGISTRY))
    assert store.get("d1").verdict is Verdict.PASS

    reg = load_source_registry(SOURCE_REGISTRY)
    reg["ingest-a"] = {**reg["ingest-a"], "status": "revoked"}
    resweep(store, reg)

    assert store.get("p1").verdict is Verdict.BLOCKED  # parent's source revoked
    assert store.get("d1").verdict is Verdict.BLOCKED  # derivative tainted via lineage
