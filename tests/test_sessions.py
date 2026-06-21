"""Tests for session anchors: the cloud stream's account-attestation as a witness.

A session attestation is corroboration of an authenticated channel, never custody.
These check it round-trips, verifies honestly (unsigned -> unverified; signed ->
verified to its issuer, pinnable; tampering caught), and resolves through the
`session:` anchor scheme.
"""

from __future__ import annotations

from authorship import (
    SessionAttestation,
    Signer,
    attest,
    verify_attestation,
    verify_anchor,
)


def test_attest_unsigned_is_a_recorded_claim_only():
    att = attest(account="github:anisedamm", session_ref="sess-1",
                 email="a@e.com", issuer="claude-code")
    assert att.signature is None
    v = verify_attestation(att)
    assert v.resolved is None and "not cryptographically witnessed" in v.detail


def test_attest_signed_verifies_to_its_issuer():
    s = Signer.generate()
    att = attest(account="github:anisedamm", session_ref="sess-1",
                 issuer="claude-code", signer=s)
    assert att.signature and att.public_key == s.public_key_hex
    v = verify_attestation(att)
    assert v.resolved is True and "never custody" in v.detail


def test_signed_attestation_can_be_pinned():
    s = Signer.generate()
    att = attest(account="x", session_ref="sess", issuer="iss", signer=s)
    assert verify_attestation(att, expected_public_key=s.public_key_hex).resolved is True
    other = Signer.generate()
    v = verify_attestation(att, expected_public_key=other.public_key_hex)
    assert v.resolved is False and "unexpected key" in v.detail


def test_tampering_a_signed_attestation_is_caught():
    s = Signer.generate()
    att = attest(account="x", session_ref="sess", issuer="iss", signer=s)
    att.account = "impostor"                       # altered after signing
    assert verify_attestation(att).resolved is False


def test_write_read_roundtrip(tmp_path):
    s = Signer.generate()
    att = attest(account="github:anisedamm", session_ref="sess-1",
                 email="a@e.com", issuer="claude-code", signer=s)
    path = att.write(tmp_path / "authorship_session.json")
    loaded = SessionAttestation.read(path)
    assert loaded == att and verify_attestation(loaded).resolved is True


# --- through the anchor scheme --------------------------------------------

def test_session_anchor_resolves_signed(tmp_path):
    s = Signer.generate()
    attest(account="x", session_ref="sess", issuer="iss", signer=s).write(
        tmp_path / "s.json")
    status = verify_anchor("session:s.json", repo=str(tmp_path))
    assert status.scheme == "session" and status.resolved is True


def test_session_anchor_unsigned_is_unverified_not_broken(tmp_path):
    attest(account="x", session_ref="sess", issuer="iss").write(tmp_path / "s.json")
    status = verify_anchor("session:s.json", repo=str(tmp_path))
    # unverified (None), NOT broken (False) - so it never fails signal/audit
    assert status.resolved is None


def test_session_anchor_missing_file_is_broken(tmp_path):
    status = verify_anchor("session:nope.json", repo=str(tmp_path))
    assert status.resolved is False and "not found" in status.detail
