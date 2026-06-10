"""Tests for Ed25519 authorship signing (the WHO pillar)."""

from __future__ import annotations

from integrity_pipeline import Authorship, build_proof, verify_proof
from integrity_pipeline.signing import (
    generate_signing_key,
    public_key_hex,
    private_key_hex,
    load_private_key,
    sign_bytes,
    verify_bytes,
    make_attestation_signer,
    make_author_verifier,
    attestation_payload,
)


def test_sign_and_verify_bytes():
    key = generate_signing_key()
    pub = public_key_hex(key)
    sig = sign_bytes(key, b"hello")
    assert sig.startswith("ed25519:")
    assert verify_bytes(pub, sig, b"hello") is True
    assert verify_bytes(pub, sig, b"tampered") is False        # message changed
    other = public_key_hex(generate_signing_key())
    assert verify_bytes(other, sig, b"hello") is False         # wrong key


def test_private_key_roundtrips():
    key = generate_signing_key()
    reloaded = load_private_key(private_key_hex(key))
    assert public_key_hex(reloaded) == public_key_hex(key)


def test_attestation_signer_and_author_verifier():
    key = generate_signing_key()
    signer = make_attestation_signer(key)
    fields = {
        "record_id": "thy", "kind": "concept", "raw_digest": "sha256:abc",
        "originator": "anise.damm", "constructor": "anise.damm",
        "derived_from": [], "role": "", "created_on": "2026-06-01",
    }
    sig = signer(fields)
    att = {**fields, "signature": sig}
    verify = make_author_verifier({"anise.damm": public_key_hex(key)})
    assert verify(att) is True
    # Editing a bound field invalidates the signature.
    assert verify({**att, "originator": "someone.else"}) is False
    assert verify({**att, "raw_digest": "sha256:forged"}) is False
    # Unsigned / unknown author -> not verified.
    assert verify({**fields, "signature": ""}) is False
    assert make_author_verifier({})(att) is False


def test_signed_authorship_proof_verifies_with_author_key():
    key = generate_signing_key()
    a = Authorship()
    a.register_concept("a signed original idea", record_id="thy", originator="anise.damm",
                       created_on="2026-06-01", signing_key=key)
    bundle = build_proof(a.ledger, "thy")
    assert bundle["attestation"]["signature"].startswith("ed25519:")

    verifier = make_author_verifier({"anise.damm": public_key_hex(key)})
    # Integrity + inclusion AND a valid author signature.
    assert verify_proof(bundle, verify_signature=verifier) == []
    # A wrong author key fails the signature check.
    wrong = make_author_verifier({"anise.damm": public_key_hex(generate_signing_key())})
    assert any("signature" in p for p in verify_proof(bundle, verify_signature=wrong))


def test_tampering_a_signed_attestation_is_caught_two_ways():
    key = generate_signing_key()
    a = Authorship()
    a.register_construction("code", record_id="impl", originator="anise.damm",
                            constructor="claude", derived_from=[], created_on="2026-06-02",
                            signing_key=key)
    bundle = build_proof(a.ledger, "impl")
    bundle["attestation"]["constructor"] = "imposter"  # forge the builder
    verifier = make_author_verifier({"anise.damm": public_key_hex(key)})
    problems = verify_proof(bundle, verify_signature=verifier)
    # Caught by BOTH the entry-hash recomputation and the signature.
    assert any("tampered" in p for p in problems)
    assert any("signature" in p for p in problems)
