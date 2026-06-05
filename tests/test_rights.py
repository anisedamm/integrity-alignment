"""Tests for D1 - resolving authorization/consent references to a live status."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from integrity_pipeline import (
    gate_provenance,
    Verdict,
    RefStatus,
    load_source_registry,
    load_rights_registry,
    make_registry_resolver,
    hmac_signature,
    ProvenanceStore,
    resweep,
)

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = load_source_registry(ROOT / "trusted_source_registry.yaml")
RIGHTS_PATH = ROOT / "rights_registry.yaml"
PARTNER_KEY = "test-secret-x"


def restricted_block(**overrides) -> dict:
    """A signed partner-feed-x (restricted, requires consent) block."""
    block = {
        "record_id": "r-001",
        "source_id": "partner-feed-x",
        "acquisition_method": "partner_feed",
        "access_class": "restricted",
        "license": "proprietary",
        "authorization_ref": "contract-42",
        "consent_ref": "consent-7",
        "acquired_at": "2026-06-01T00:00:00Z",
        "integrity_digest": "sha256:abc",
        "provenance_signature": "x",
    }
    block.update(overrides)
    block["provenance_signature"] = hmac_signature(block, PARTNER_KEY)
    return block


def resolver(as_of: date | None = None):
    return make_registry_resolver(load_rights_registry(RIGHTS_PATH), as_of=as_of)


# --- resolver unit behaviour ----------------------------------------------

def test_resolver_classifies_each_status():
    r = resolver(as_of=date(2026, 6, 5))
    assert r("contract-42") is RefStatus.ACTIVE
    assert r("contract-revoked") is RefStatus.REVOKED
    assert r("consent-expired") is RefStatus.EXPIRED
    assert r("never-heard-of-it") is RefStatus.UNKNOWN


# --- gate behaviour with a real resolver ----------------------------------

def test_active_authorization_and_consent_pass():
    block = restricted_block()  # contract-42 + consent-7, both active
    assert gate_provenance(block, REGISTRY, resolve_ref=resolver()).verdict is Verdict.PASS


def test_revoked_authorization_blocks():
    result = gate_provenance(
        restricted_block(authorization_ref="contract-revoked"), REGISTRY, resolve_ref=resolver()
    )
    assert result.verdict is Verdict.BLOCKED
    assert any("revoked" in r for r in result.reasons)


def test_expired_consent_blocks():
    result = gate_provenance(
        restricted_block(consent_ref="consent-expired"),
        REGISTRY,
        resolve_ref=resolver(as_of=date(2026, 6, 5)),
    )
    assert result.verdict is Verdict.BLOCKED
    assert any("expired" in r for r in result.reasons)


def test_unknown_reference_is_unverifiable():
    # An otherwise-valid record whose authorization cannot be resolved is
    # quarantined (UNVERIFIABLE), not blocked and not admitted.
    result = gate_provenance(
        restricted_block(authorization_ref="mystery-ref"), REGISTRY, resolve_ref=resolver()
    )
    assert result.verdict is Verdict.UNVERIFIABLE
    assert any("could not be resolved" in r for r in result.reasons)


def test_default_resolver_is_presence_only():
    # Backward-compat: without an injected resolver, any present ref passes.
    block = restricted_block(authorization_ref="contract-revoked")
    assert gate_provenance(block, REGISTRY).verdict is Verdict.PASS


# --- rights revocation propagates through the re-gating sweep --------------

def test_resweep_propagates_a_rights_revocation():
    block = restricted_block(authorization_ref="contract-42")
    store = ProvenanceStore()
    store.add(block, gate_provenance(block, REGISTRY, resolve_ref=resolver()))
    assert store.get("r-001").verdict is Verdict.PASS

    # contract-42 is later revoked in the rights system.
    rights = load_rights_registry(RIGHTS_PATH)
    rights["contract-42"] = {**rights["contract-42"], "status": "revoked"}
    report = resweep(store, REGISTRY, resolve_ref=make_registry_resolver(rights))

    assert store.get("r-001").verdict is Verdict.BLOCKED
    assert len(report.revoked) == 1
