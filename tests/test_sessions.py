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
    Identity,
    Key,
    attest,
    verify_attestation,
    verify_anchor,
    append_session,
    load_sessions,
    constellation,
    unified_session_key,
    ROLE_ROOT,
    ROLE_DELEGATED,
    STREAM_COMPUTER,
    STREAM_CLOUD,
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


# --- the constellation: many sessions, one unified identifier + cloud key -----

def _identity_with_cloud_key():
    return Identity(
        id="identity:anise",
        names=["anise.damm"],
        accounts=["github:anisedamm"],
        keys=[
            Key(fingerprint="SHA256:root", fmt="ssh", role=ROLE_ROOT, stream=STREAM_COMPUTER),
            Key(fingerprint="GPGCLOUD", fmt="gpg", role=ROLE_DELEGATED, stream=STREAM_CLOUD),
        ],
    )


def test_unified_session_key_is_the_cloud_delegate():
    k = unified_session_key(_identity_with_cloud_key())
    assert k is not None and k.fingerprint == "GPGCLOUD"


def test_constellation_log_roundtrip(tmp_path):
    log = tmp_path / "sessions.jsonl"
    append_session(attest(account="github:anisedamm", session_ref="s1"), log)
    append_session(attest(account="github:anisedamm", session_ref="s2"), log)
    assert [a.session_ref for a in load_sessions(log)] == ["s1", "s2"]
    assert load_sessions(tmp_path / "absent.jsonl") == []


def test_constellation_links_sessions_by_account_identity_or_key():
    ident = _identity_with_cloud_key()
    sessions = [
        attest(account="github:anisedamm", session_ref="by-account"),
        attest(account="other", session_ref="by-identity", identity="identity:anise"),
        attest(account="other", session_ref="by-key", key_fingerprint="GPGCLOUD"),
        attest(account="stranger", session_ref="not-mine"),     # belongs to no one here
    ]
    c = constellation(ident, sessions)
    refs = {m.session_ref for m in c.members}
    assert refs == {"by-account", "by-identity", "by-key"}
    assert c.unified_key == "GPGCLOUD" and c.accounts == ["github:anisedamm"]


def test_constellation_reports_each_members_verification():
    ident = _identity_with_cloud_key()
    s = Signer.generate()
    sessions = [
        attest(account="github:anisedamm", session_ref="signed", issuer="iss", signer=s),
        attest(account="github:anisedamm", session_ref="bare"),
    ]
    c = constellation(ident, sessions)
    by_ref = {m.session_ref: m.resolved for m in c.members}
    assert by_ref["signed"] is True and by_ref["bare"] is None
    assert c.verified == 1


def test_constellation_with_no_cloud_key_or_sessions():
    ident = Identity(id="identity:solo", names=["solo"], accounts=["github:solo"],
                     keys=[Key(fingerprint="r", fmt="ssh", role=ROLE_ROOT, stream=STREAM_COMPUTER)])
    c = constellation(ident, [])
    assert c.unified_key is None and c.members == []


# --- freshness: an expired attestation is a stale witness, not a replayable one --

def test_ttl_sets_an_expiry_and_a_nonce():
    att = attest(account="x", session_ref="s", ttl_seconds=3600)
    assert att.expires_at and att.expires_at > att.issued_at
    assert att.nonce  # bound against replay


def test_expired_attestation_is_unverified_even_if_signed():
    s = Signer.generate()
    att = attest(account="x", session_ref="s", issuer="iss", ttl_seconds=3600, signer=s)
    fresh = verify_attestation(att)                     # now() < expiry
    assert fresh.resolved is True
    stale = verify_attestation(att, now="2099-01-01T00:00:00+00:00")
    assert stale.resolved is None and "expired" in stale.detail


def test_unexpired_signed_attestation_still_verifies():
    s = Signer.generate()
    att = attest(account="x", session_ref="s", issuer="iss", ttl_seconds=86400, signer=s)
    assert verify_attestation(att, now="2000-01-01T00:00:00+00:00").resolved is True


def test_nonce_is_unique_per_attestation():
    a = attest(account="x", session_ref="s")
    b = attest(account="x", session_ref="s")
    assert a.nonce != b.nonce
