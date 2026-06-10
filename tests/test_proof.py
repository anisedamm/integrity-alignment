"""Tests for portable proof bundles + the standalone verifier."""

from __future__ import annotations

import json

import pytest

from integrity_pipeline import AttestationLedger, build_proof, verify_proof


def populated_ledger() -> AttestationLedger:
    led = AttestationLedger()
    led.attest_concept("original theory", record_id="thy", originator="anise.damm", created_on="2026-06-01")
    led.attest_construction(
        "code", record_id="impl", originator="anise.damm", constructor="claude",
        derived_from=["thy"], created_on="2026-06-02",
    )
    led.attest_concept("another idea", record_id="idea2", originator="anise.damm", created_on="2026-06-03")
    return led


def test_build_and_verify_a_clean_bundle():
    led = populated_ledger()
    bundle = build_proof(led, "impl")
    assert verify_proof(bundle) == []
    assert bundle["attributed_source"] == "anise.damm"
    assert bundle["attestation"]["constructor"] == "claude"


def test_bundle_is_plain_json_serializable():
    bundle = build_proof(populated_ledger(), "thy")
    # A stranger must be able to carry/verify it with standard tools.
    assert verify_proof(json.loads(json.dumps(bundle))) == []


def test_tampering_the_attestation_is_detected():
    bundle = build_proof(populated_ledger(), "impl")
    bundle["attestation"]["originator"] = "someone.else"  # forge the source
    problems = verify_proof(bundle)
    assert any("tampered" in p for p in problems)


def test_tampering_the_root_breaks_inclusion():
    bundle = build_proof(populated_ledger(), "impl")
    bundle["merkle_root"] = "0" * 64
    assert any("inclusion proof" in p for p in verify_proof(bundle))


def test_swapping_in_another_records_proof_is_detected():
    led = populated_ledger()
    good = build_proof(led, "impl")
    other = build_proof(led, "idea2")
    # Keep impl's attestation but paste idea2's inclusion proof -> must fail.
    forged = {**good, "inclusion_proof": other["inclusion_proof"]}
    assert verify_proof(forged) != []


def test_signature_verifier_is_consulted_when_supplied():
    bundle = build_proof(populated_ledger(), "impl")
    assert verify_proof(bundle, verify_signature=lambda att: True) == []
    assert any("signature" in p for p in verify_proof(bundle, verify_signature=lambda att: False))


def test_unknown_record_raises():
    with pytest.raises(KeyError):
        build_proof(populated_ledger(), "nope")
