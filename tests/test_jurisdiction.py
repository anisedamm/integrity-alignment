"""Tests for jurisdiction scoping in P1 and derivation."""

from __future__ import annotations

from pathlib import Path

import pytest

from integrity_pipeline import (
    gate_provenance,
    derive_provenance,
    load_source_registry,
    Verdict,
    StoredRecord,
)

REGISTRY = load_source_registry(Path(__file__).resolve().parents[1] / "trusted_source_registry.yaml")


def block(record_id="r", **overrides) -> dict:
    b = {
        "record_id": record_id,
        "source_id": "ingest-a",  # registry jurisdictions: [US, EU]
        "acquisition_method": "internal",
        "access_class": "public",
        "license": "proprietary",
        "authorization_ref": "n/a",
        "consent_ref": "n/a",
        "acquired_at": "2026-06-01T00:00:00Z",
        "integrity_digest": "sha256:abc",
        "provenance_signature": "sig:ok",
    }
    b.update(overrides)
    return b


# --- gate scoping ---------------------------------------------------------

def test_pass_carries_cleared_jurisdictions_not_a_global_green():
    result = gate_provenance(block(), REGISTRY)
    assert result.verdict is Verdict.PASS
    assert result.jurisdictions == ["US", "EU"]  # scoped, from the source


def test_use_in_a_cleared_jurisdiction_passes():
    assert gate_provenance(block(), REGISTRY, use_jurisdiction="US").verdict is Verdict.PASS


def test_use_outside_cleared_jurisdiction_is_blocked():
    result = gate_provenance(block(), REGISTRY, use_jurisdiction="JP")
    assert result.verdict is Verdict.BLOCKED
    assert any("jurisdiction" in r for r in result.reasons)


def test_block_jurisdiction_overrides_source_scope():
    glob = block(jurisdiction=["*"])  # explicitly global
    assert gate_provenance(glob, REGISTRY, use_jurisdiction="JP").verdict is Verdict.PASS


# --- derivation intersection ----------------------------------------------

def test_derivation_intersects_parent_jurisdictions():
    a = block("a", jurisdiction=["US", "EU"])
    b = StoredRecord("b", block("b", jurisdiction=["EU", "JP"]), Verdict.PASS, ever_admitted=True)
    derived = derive_provenance(
        [a, b], registry=REGISTRY, record_id="d", source_id="internal-derived",
        integrity_digest="sha256:x", attribution=["a", "b"],
    )
    assert derived["jurisdiction"] == ["EU"]  # only where both are cleared


def test_derivation_inherits_source_scope_when_block_unspecified():
    # No block jurisdiction -> the parent's source scope (ingest-a: US, EU) is used.
    derived = derive_provenance(
        [block("p")], registry=REGISTRY, record_id="d", source_id="internal-derived",
        integrity_digest="sha256:x", attribution=["p"],
    )
    assert derived["jurisdiction"] == ["EU", "US"]


def test_string_jurisdiction_is_not_exploded_into_characters():
    # Regression: jurisdiction="US" must mean ["US"], not ['U','S'].
    result = gate_provenance(block(jurisdiction="US"), REGISTRY, use_jurisdiction="US")
    assert result.verdict is Verdict.PASS
    assert result.jurisdictions == ["US"]


def test_use_jurisdiction_is_case_insensitive():
    assert gate_provenance(block(), REGISTRY, use_jurisdiction="us").verdict is Verdict.PASS


def test_empty_jurisdiction_means_nowhere_not_source_scope():
    # An explicit empty scope must not be silently widened to the source's.
    result = gate_provenance(block(jurisdiction=[]), REGISTRY, use_jurisdiction="US")
    assert result.verdict is Verdict.BLOCKED


def test_non_iterable_jurisdiction_does_not_crash():
    result = gate_provenance(block(jurisdiction=123), REGISTRY)
    assert result.jurisdictions == ["123"]  # coerced, never a crash


def test_derivation_does_not_explode_string_jurisdictions():
    a = block("a", jurisdiction="US")
    b = StoredRecord("b", block("b", jurisdiction="US"), Verdict.PASS, ever_admitted=True)
    derived = derive_provenance(
        [a, b], registry=REGISTRY, record_id="d", source_id="internal-derived",
        integrity_digest="sha256:x", attribution=["a", "b"],
    )
    assert derived["jurisdiction"] == ["US"]


def test_derivation_with_no_common_jurisdiction_is_refused():
    a = block("a", jurisdiction=["US"])
    b = StoredRecord("b", block("b", jurisdiction=["JP"]), Verdict.PASS, ever_admitted=True)
    with pytest.raises(ValueError, match="jurisdiction"):
        derive_provenance(
            [a, b], registry=REGISTRY, record_id="d", source_id="internal-derived",
            integrity_digest="sha256:x", attribution=["a", "b"],
        )


def test_derivation_treats_empty_parent_jurisdiction_as_nowhere():
    # Regression: a parent cleared NOWHERE ([]) must not widen to global and let
    # the derivative inherit the other parent's scope.
    a = block("a", jurisdiction=["US"])
    nowhere = StoredRecord("b", block("b", jurisdiction=[]), Verdict.PASS, ever_admitted=True)
    with pytest.raises(ValueError, match="jurisdiction"):
        derive_provenance(
            [a, nowhere], registry=REGISTRY, record_id="d", source_id="internal-derived",
            integrity_digest="sha256:x", attribution=["a", "b"],
        )
