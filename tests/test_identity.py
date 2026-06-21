"""Tests for the dual-stream identity: binding a person to their keys.

The computer stream is custody you hold; the cloud stream is a delegated key that
lives in a web environment. These check the binding round-trips, that the ledger
attestation is tamper-evident, that a delegated key is only trusted once ratified,
and that the verification tiers keep proof and proxy in different words.
"""

from __future__ import annotations

import pytest

from authorship import (
    Identity,
    Key,
    Ledger,
    Signer,
    record_identity,
    verify_identity,
    classify_key,
    effective_tier,
    ratify,
    corroborate_identity,
    classify_commit,
    CORROBORATED,
    UNCORROBORATED,
    TIER_BROKEN,
    IDENTITY_KIND,
    ROLE_ROOT,
    ROLE_DELEGATED,
    STREAM_COMPUTER,
    STREAM_CLOUD,
    TIER_KEY_VERIFIED,
    TIER_DELEGATED,
    TIER_PROPOSED,
    TIER_UNATTESTED,
)


def _identity() -> Identity:
    return Identity(
        id="identity:anise",
        names=["anise.damm"],
        emails=["anise.damm@gmail.com"],
        accounts=["github:anisedamm"],
        keys=[
            Key(fingerprint="SHA256:rootkeyfingerprint", fmt="ssh",
                role=ROLE_ROOT, stream=STREAM_COMPUTER, note="local SSH key"),
            Key(fingerprint="GPGFPR123", fmt="gpg",
                role=ROLE_DELEGATED, stream=STREAM_CLOUD, note="web session key"),
        ],
    )


def _ledger(tmp_path) -> Ledger:
    return Ledger(tmp_path / "ledger.jsonl")


# --- The binding file -----------------------------------------------------

def test_identity_write_read_roundtrip(tmp_path):
    ident = _identity()
    ident.write(tmp_path)
    loaded = Identity.read(tmp_path)
    assert loaded is not None
    assert loaded.id == ident.id
    assert loaded.emails == ["anise.damm@gmail.com"]
    assert [k.fingerprint for k in loaded.keys] == [k.fingerprint for k in ident.keys]
    assert all(isinstance(k, Key) for k in loaded.keys)


def test_read_missing_identity_is_none(tmp_path):
    assert Identity.read(tmp_path) is None


def test_streams_partition_keys(tmp_path):
    ident = _identity()
    assert [k.stream for k in ident.computer_keys] == [STREAM_COMPUTER]
    assert [k.stream for k in ident.cloud_keys] == [STREAM_CLOUD]


# --- The ledger attestation (tamper-evidence) -----------------------------

def test_record_identity_is_a_non_work_metadata_record(tmp_path):
    led = _ledger(tmp_path)
    ident = _identity()
    rec = record_identity(led, ident, author="anise.damm")
    assert rec.kind == IDENTITY_KIND
    assert rec.id == "identity:anise"
    # the binding's fingerprint is what the chain holds, not the raw binding
    assert rec.content_hash


def test_verify_identity_matches_then_detects_tamper(tmp_path):
    led = _ledger(tmp_path)
    ident = _identity()
    ident.write(tmp_path)
    record_identity(led, ident, author="anise.damm")

    v = verify_identity(led, tmp_path)
    assert v.ok and not v.root_ratified

    # alter the on-disk binding after it was attested -> mismatch is caught
    tampered = Identity.read(tmp_path)
    tampered.emails.append("impostor@example.com")
    tampered.write(tmp_path)
    v2 = verify_identity(led, tmp_path)
    assert not v2.ok and "differs" in v2.reason


def test_verify_identity_without_disk_or_attestation(tmp_path):
    led = _ledger(tmp_path)
    assert not verify_identity(led, tmp_path).ok           # no file on disk
    _identity().write(tmp_path)
    assert not verify_identity(led, tmp_path).ok           # file but no attestation


def test_root_signed_attestation_reports_ratified(tmp_path):
    led = _ledger(tmp_path)
    ident = _identity()
    ident.write(tmp_path)
    record_identity(led, ident, author="anise.damm", signer=Signer.generate())
    v = verify_identity(led, tmp_path)
    assert v.ok and v.root_ratified
    assert led.verify().ok and led.verify().signed == 1


def test_latest_attestation_wins_after_rebinding(tmp_path):
    led = _ledger(tmp_path)
    ident = _identity()
    ident.write(tmp_path)
    record_identity(led, ident, author="anise.damm")
    # add a key, re-write, re-attest: the newest attestation must match the file
    ident.keys.append(Key(fingerprint="GPGFPR456", fmt="gpg",
                          role=ROLE_DELEGATED, stream=STREAM_CLOUD))
    ident.write(tmp_path)
    record_identity(led, ident, author="anise.damm")
    assert verify_identity(led, tmp_path).ok


# --- Verification tiers (proof vs proxy, kept in different words) ----------

def test_classify_root_key_is_custody():
    ident = _identity()
    tier, why = classify_key(ident, "SHA256:rootkeyfingerprint")
    assert tier == TIER_KEY_VERIFIED and "custody" in why


def test_classify_unratified_delegate_is_proposed_not_custody():
    ident = _identity()                       # delegated key starts unratified
    tier, why = classify_key(ident, "GPGFPR123")
    assert tier == TIER_PROPOSED and "not custody" in why


def test_classify_ratified_delegate_is_delegated():
    ident = _identity()
    ident.key_by_fingerprint("GPGFPR123").ratified = True
    tier, why = classify_key(ident, "GPGFPR123")
    assert tier == TIER_DELEGATED and "never the root key" in why


def test_classify_unknown_key_is_unattested():
    tier, why = classify_key(_identity(), "not-a-bound-key")
    assert tier == TIER_UNATTESTED


def test_tiers_are_distinct_words():
    # the discipline: each tier is its own word so a weaker cannot wear a
    # stronger's clothes
    assert len({TIER_KEY_VERIFIED, TIER_DELEGATED, TIER_PROPOSED, TIER_UNATTESTED}) == 4


# --- Ratification: the root authorises a delegated key (PROPOSED -> DELEGATED) --

def test_ratify_root_signs_and_promotes_delegate(tmp_path):
    led = _ledger(tmp_path)
    ident = _identity()
    ident.write(tmp_path)
    record_identity(led, ident, author="anise.damm")          # proposed, unsigned

    root = Signer.generate()
    ratify(led, ident, root_signer=root, root=tmp_path)

    # the delegate is now ratified, the new attestation is root-signed
    assert ident.key_by_fingerprint("GPGFPR123").ratified
    v = verify_identity(led, tmp_path)
    assert v.ok and v.root_ratified
    assert effective_tier(ident, "GPGFPR123", root_ratified=v.root_ratified)[0] == TIER_DELEGATED


def test_ratify_only_named_delegates(tmp_path):
    led = _ledger(tmp_path)
    ident = _identity()
    ident.keys.append(Key(fingerprint="GPGFPR456", fmt="gpg",
                          role=ROLE_DELEGATED, stream=STREAM_CLOUD))
    ident.write(tmp_path)
    ratify(led, ident, root_signer=Signer.generate(), root=tmp_path,
           delegates=["GPGFPR123"])
    assert ident.key_by_fingerprint("GPGFPR123").ratified
    assert not ident.key_by_fingerprint("GPGFPR456").ratified


def test_ratify_with_no_delegates_raises(tmp_path):
    led = _ledger(tmp_path)
    ident = Identity(id="identity:x", names=["x"],
                     keys=[Key(fingerprint="r", fmt="ssh", role=ROLE_ROOT)])
    ident.write(tmp_path)
    with pytest.raises(ValueError):
        ratify(led, ident, root_signer=Signer.generate(), root=tmp_path)


def test_effective_tier_downgrades_unsigned_ratified_claim():
    # a 'ratified' flag with no root signature behind it must not read as DELEGATED
    ident = _identity()
    ident.key_by_fingerprint("GPGFPR123").ratified = True
    assert classify_key(ident, "GPGFPR123")[0] == TIER_DELEGATED            # binding claims it
    tier, why = effective_tier(ident, "GPGFPR123", root_ratified=False)     # ledger disagrees
    assert tier == TIER_PROPOSED and "not root-signed" in why


def test_effective_tier_leaves_root_key_alone():
    ident = _identity()
    assert effective_tier(ident, "SHA256:rootkeyfingerprint",
                          root_ratified=False)[0] == TIER_KEY_VERIFIED


# --- Person-level corroboration (the system's own recognition, a proxy) --------

_WORK = ("Integrity is a hash and is proof. Authorship is a similarity and is a "
         "proxy. A timestamp is an order and is proof only as far as its anchor.")


def test_corroborates_a_work_consistent_with_the_identitys_corpus(tmp_path):
    led = _ledger(tmp_path)
    led.register(artifact_id="w1", author="anise.damm", title="W1", text=_WORK)
    ident = _identity()                       # names include anise.damm
    c = corroborate_identity(_WORK, led, ident)
    assert c.tier == CORROBORATED and c.signal == 1.0 and c.closest_id == "w1"
    assert "proxy" in c.verdict and "never proof" in c.verdict


def test_unrelated_work_is_not_corroborated(tmp_path):
    led = _ledger(tmp_path)
    led.register(artifact_id="w1", author="anise.damm", title="W1", text=_WORK)
    c = corroborate_identity("totally unrelated text about gardening tomatoes",
                             led, _identity())
    assert c.tier != CORROBORATED


def test_empty_corpus_is_uncorroborated(tmp_path):
    led = _ledger(tmp_path)
    c = corroborate_identity(_WORK, led, _identity())
    assert c.tier == UNCORROBORATED and c.corpus_size == 0


def test_corroboration_is_scoped_to_the_identitys_names(tmp_path):
    led = _ledger(tmp_path)
    led.register(artifact_id="w1", author="someone.else", title="W1", text=_WORK)
    c = corroborate_identity(_WORK, led, _identity())   # anise.damm, not someone.else
    assert c.corpus_size == 0 and c.tier == UNCORROBORATED


def test_portable_accepts_identity_object_id_string_or_disk(tmp_path):
    led = _ledger(tmp_path)
    led.register(artifact_id="w1", author="solo", title="W1", text=_WORK)
    # an id string falls back to treating it as a single name when no binding matches
    c = corroborate_identity(_WORK, led, "solo", root=tmp_path)
    assert c.identity_id == "solo" and c.tier == CORROBORATED
    # and reads the on-disk binding when nothing is passed
    _identity().write(tmp_path)
    led.register(artifact_id="w2", author="anise.damm", title="W2", text=_WORK)
    c2 = corroborate_identity(_WORK, led, root=tmp_path)
    assert c2.identity_id == "identity:anise" and c2.tier == CORROBORATED


def test_corroborate_without_identity_or_disk_raises(tmp_path):
    with pytest.raises(ValueError):
        corroborate_identity(_WORK, _ledger(tmp_path), root=tmp_path)


# --- verify-commit: bridge a git signature to the identity tiers ---------------

ROOT_FPR = "SHA256:rootkeyfingerprint"
CLOUD_FPR = "GPGFPR123"


def test_commit_signed_by_root_key_is_key_verified():
    cv = classify_commit(_identity(), sig_status="G", signing_fingerprint=ROOT_FPR,
                         committer_email="anise.damm@gmail.com")
    assert cv.tier == TIER_KEY_VERIFIED and cv.email_matches


def test_commit_signed_by_ratified_cloud_key_is_delegated():
    ident = _identity()
    ident.key_by_fingerprint(CLOUD_FPR).ratified = True   # root authorised the delegate
    cv = classify_commit(ident, sig_status="G", signing_fingerprint=CLOUD_FPR,
                         root_ratified=True)
    assert cv.tier == TIER_DELEGATED


def test_commit_signed_by_unratified_cloud_key_is_proposed():
    cv = classify_commit(_identity(), sig_status="G", signing_fingerprint=CLOUD_FPR,
                         root_ratified=False)
    assert cv.tier == TIER_PROPOSED


def test_validly_signed_by_a_foreign_key_is_unattested():
    cv = classify_commit(_identity(), sig_status="G", signing_fingerprint="SHA256:stranger")
    assert cv.tier == TIER_UNATTESTED


def test_unsigned_commit_is_unattested():
    cv = classify_commit(_identity(), sig_status="N")
    assert cv.tier == TIER_UNATTESTED and "no signature" in cv.detail


def test_bad_signature_is_broken():
    cv = classify_commit(_identity(), sig_status="B", signing_fingerprint=ROOT_FPR)
    assert cv.tier == TIER_BROKEN


def test_expired_or_revoked_key_signature_is_broken():
    assert classify_commit(_identity(), sig_status="X", signing_fingerprint=ROOT_FPR).tier == TIER_BROKEN
    assert classify_commit(_identity(), sig_status="R", signing_fingerprint=ROOT_FPR).tier == TIER_BROKEN


def test_uncheckable_signature_is_unattested():
    cv = classify_commit(_identity(), sig_status="E", signing_fingerprint=ROOT_FPR)
    assert cv.tier == TIER_UNATTESTED and "unavailable" in cv.detail


def test_email_mismatch_is_noted_but_does_not_change_tier():
    cv = classify_commit(_identity(), sig_status="G", signing_fingerprint=ROOT_FPR,
                         committer_email="someone@else.com")
    assert cv.tier == TIER_KEY_VERIFIED and not cv.email_matches and "not bound" in cv.detail
