"""Tests for the DID / Verifiable-Credentials interop layer.

did:key is self-certifying (the key is in the identifier), so a credential it issues
verifies from the DID alone. These check the encoding round-trips, the DID document
lays out the identity's keys, and credentials verify / catch tampering.
"""

from __future__ import annotations

from authorship import (
    Identity,
    Key,
    Signer,
    did_key,
    did_key_to_public,
    did_document,
    issue_credential,
    verify_credential,
    b58encode,
    b58decode,
    ROLE_ROOT,
    ROLE_DELEGATED,
    STREAM_COMPUTER,
    STREAM_CLOUD,
)


def _identity():
    return Identity(
        id="identity:anise", names=["anise.damm"], accounts=["github:anisedamm"],
        keys=[
            Key(fingerprint="SHA256:root", fmt="ssh", role=ROLE_ROOT, stream=STREAM_COMPUTER),
            Key(fingerprint="GPGCLOUD", fmt="gpg", role=ROLE_DELEGATED, stream=STREAM_CLOUD),
        ],
    )


# --- base58 + did:key -----------------------------------------------------

def test_b58_roundtrip_including_leading_zeros():
    for raw in (b"\x00\x00abc", b"hello world", b"\xed\x01" + b"\x11" * 32):
        assert b58decode(b58encode(raw)) == raw


def test_did_key_is_self_certifying():
    pub = Signer.generate().public_key_hex
    did = did_key(pub)
    assert did.startswith("did:key:z")
    assert did_key_to_public(did) == pub        # the key is recoverable from the DID


def test_did_key_to_public_rejects_non_didkey():
    import pytest
    with pytest.raises(ValueError):
        did_key_to_public("did:web:example.com")


# --- DID document ---------------------------------------------------------

def test_did_document_lays_out_the_keys():
    s = Signer.generate()
    doc = did_document(_identity(), s.public_key_hex)
    assert doc["id"] == did_key(s.public_key_hex)
    types = [m["type"] for m in doc["verificationMethod"]]
    assert "Ed25519VerificationKey2020" in types
    # the git keys are linked by fingerprint
    fps = [m.get("fingerprint") for m in doc["verificationMethod"]]
    assert "SHA256:root" in fps and "GPGCLOUD" in fps
    assert doc["alsoKnownAs"] == ["github:anisedamm"]


# --- verifiable credentials -----------------------------------------------

def test_issue_and_verify_credential_self_certifying():
    s = Signer.generate()
    vc = issue_credential({"id": "identity:anise", "claim": "binding"},
                          signer=s, credential_type="IdentityBinding")
    assert vc["issuer"] == did_key(s.public_key_hex)
    ok, detail = verify_credential(vc)              # key taken from the issuer DID
    assert ok and "verified" in detail


def test_tampered_credential_fails():
    s = Signer.generate()
    vc = issue_credential({"id": "x", "claim": "binding"},
                          signer=s, credential_type="IdentityBinding")
    vc["credentialSubject"]["claim"] = "forged"
    ok, _ = verify_credential(vc)
    assert not ok


def test_credential_verify_with_wrong_key_fails():
    s = Signer.generate()
    vc = issue_credential({"id": "x"}, signer=s, credential_type="T")
    other = Signer.generate()
    ok, _ = verify_credential(vc, public_key_hex=other.public_key_hex)
    assert not ok


def test_credential_carries_standard_vc_shape():
    s = Signer.generate()
    vc = issue_credential({"id": "x"}, signer=s, credential_type="SessionAttestation")
    assert vc["@context"][0].startswith("https://www.w3.org/2018/credentials")
    assert vc["type"] == ["VerifiableCredential", "SessionAttestation"]
    assert vc["proof"]["type"] == "Ed25519Signature2020"
