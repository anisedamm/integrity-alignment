"""Tests for P1 - the provenance gate (PASS / BLOCKED / UNVERIFIABLE)."""

from __future__ import annotations

from pathlib import Path

import pytest

from integrity_pipeline import (
    gate_provenance,
    gate_batch,
    Verdict,
    load_source_registry,
    hmac_signature,
)
from integrity_pipeline.p1_provenance import default_verify_signature

REGISTRY_PATH = Path(__file__).resolve().parents[1] / "trusted_source_registry.yaml"
REGISTRY = load_source_registry(REGISTRY_PATH)
PARTNER_KEY = "test-secret-x"


def make_block(**overrides) -> dict:
    """A clean, fully-specified provenance block for a public source."""
    block = {
        "record_id": "r-001",
        "source_id": "ingest-a",
        "acquisition_method": "internal",
        "access_class": "public",
        "license": "proprietary",
        "authorization_ref": "n/a",
        "consent_ref": "n/a",
        "acquired_at": "2026-06-01T00:00:00Z",
        "integrity_digest": "sha256:abc",
        "provenance_signature": "sig:ok",
    }
    block.update(overrides)
    return block


def restricted_block(**overrides) -> dict:
    """A partner-feed-x (restricted, HMAC) block, correctly signed."""
    block = make_block(
        source_id="partner-feed-x",
        access_class="restricted",
        acquisition_method="partner_feed",
        license="proprietary",
        authorization_ref="contract-42",
        consent_ref="consent-7",
    )
    block.update(overrides)
    block["provenance_signature"] = hmac_signature(block, PARTNER_KEY)
    return block


# --- PASS -----------------------------------------------------------------

def test_pass_clean_public_record():
    result = gate_provenance(make_block(), REGISTRY)
    assert result.verdict is Verdict.PASS
    assert result.passed
    assert result.reasons == []


def test_pass_restricted_with_authorization_consent_and_valid_signature():
    assert gate_provenance(restricted_block(), REGISTRY).verdict is Verdict.PASS


# --- UNVERIFIABLE (cannot be evaluated; never a pass) ---------------------

def test_unverifiable_when_required_field_missing():
    block = make_block()
    del block["license"]
    result = gate_provenance(block, REGISTRY)
    assert result.verdict is Verdict.UNVERIFIABLE


def test_unverifiable_when_field_blank_or_na():
    assert gate_provenance(make_block(integrity_digest=""), REGISTRY).verdict is Verdict.UNVERIFIABLE
    assert gate_provenance(make_block(record_id="n/a"), REGISTRY).verdict is Verdict.UNVERIFIABLE


def test_unverifiable_on_malformed_access_class():
    assert gate_provenance(make_block(access_class="semi-public"), REGISTRY).verdict is Verdict.UNVERIFIABLE


def test_unverifiable_on_nonstring_required_field():
    # Regression: an unhashable/non-string field value must not crash the gate.
    assert gate_provenance(make_block(record_id=["x"]), REGISTRY).verdict is Verdict.UNVERIFIABLE
    assert gate_provenance(make_block(license={"a": 1}), REGISTRY).verdict is Verdict.UNVERIFIABLE


def test_unverifiable_on_non_dict_block():
    # Regression: a non-dict block must quarantine, not raise AttributeError.
    assert gate_provenance("not-a-block", REGISTRY).verdict is Verdict.UNVERIFIABLE
    assert gate_provenance(None, REGISTRY).verdict is Verdict.UNVERIFIABLE


def test_unverifiable_on_malformed_digest_or_date():
    # Regression: present-but-malformed structural fields are not a silent pass.
    assert gate_provenance(make_block(integrity_digest="nocolon"), REGISTRY).verdict is Verdict.UNVERIFIABLE
    assert gate_provenance(make_block(acquired_at="not-a-date"), REGISTRY).verdict is Verdict.UNVERIFIABLE
    # An empty algo or empty hash is malformed too, not a silent pass.
    assert gate_provenance(make_block(integrity_digest=":abc"), REGISTRY).verdict is Verdict.UNVERIFIABLE
    assert gate_provenance(make_block(integrity_digest="sha256:"), REGISTRY).verdict is Verdict.UNVERIFIABLE


# --- BLOCKED (affirmatively disallowed) -----------------------------------

def test_blocked_unknown_source():
    result = gate_provenance(make_block(source_id="who-dis"), REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert "unknown source" in result.reasons[0]


def test_blocked_revoked_source():
    block = make_block(source_id="legacy-crawl", acquisition_method="public_crawl", license="CC-BY-4.0")
    result = gate_provenance(block, REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert any("not active" in r for r in result.reasons)


def test_blocked_access_class_claim_mismatch():
    # Claims public, but the registry says partner-feed-x is restricted.
    result = gate_provenance(make_block(source_id="partner-feed-x", access_class="public"), REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert any("access_class claim" in r for r in result.reasons)


def test_blocked_private_without_authorization():
    block = restricted_block(authorization_ref="n/a")
    result = gate_provenance(block, REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert any("without authorization_ref" in r for r in result.reasons)


def test_blocked_disallowed_acquisition_method():
    result = gate_provenance(make_block(acquisition_method="public_crawl"), REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert any("acquisition_method" in r for r in result.reasons)


def test_blocked_license_not_permitted():
    result = gate_provenance(make_block(license="GPL-3.0"), REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert any("license" in r for r in result.reasons)


def test_blocked_consent_required_but_absent():
    result = gate_provenance(restricted_block(consent_ref="n/a"), REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert any("consent" in r for r in result.reasons)


def test_blocked_authenticity_failure():
    block = restricted_block()
    block["provenance_signature"] = "INVALID"  # not a valid HMAC
    result = gate_provenance(block, REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert any("authenticity" in r for r in result.reasons)


def test_blocked_forged_origin_is_detected():
    # Threat: sign a block for partner-feed-x, then tamper the content or origin.
    # The HMAC binds those fields, so the signature no longer matches -> BLOCKED.
    block = restricted_block()
    block["integrity_digest"] = "sha256:TAMPERED"  # content changed after signing
    result = gate_provenance(block, REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert any("authenticity" in r for r in result.reasons)


def test_blocked_forged_signature_without_key():
    # An attacker who lacks the key cannot produce a valid signature.
    block = restricted_block()
    block["provenance_signature"] = "hmac-sha256:deadbeef"
    assert gate_provenance(block, REGISTRY).verdict is Verdict.BLOCKED


def test_blocked_non_public_without_authenticity_scheme():
    # partner-unsigned is restricted but offers no authenticity scheme.
    block = make_block(
        source_id="partner-unsigned",
        access_class="restricted",
        acquisition_method="partner_feed",
        authorization_ref="contract-9",
    )
    result = gate_provenance(block, REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert any("verified authenticity" in r for r in result.reasons)


# --- Authenticity helper edge cases ---------------------------------------

def test_scheme_casing_and_whitespace_normalized():
    # "NONE" / " none " must mean unverified (None), not a satisfied scheme.
    assert default_verify_signature(make_block(), {"authenticity_scheme": "NONE"}) is None
    assert default_verify_signature(make_block(), {"authenticity_scheme": " none "}) is None
    # An unknown scheme fails closed.
    assert default_verify_signature(make_block(), {"authenticity_scheme": "magic"}) is False
    # HMAC scheme with no key fails closed.
    assert default_verify_signature(restricted_block(), {"authenticity_scheme": "hmac-sha256"}) is False


# --- Registry validation --------------------------------------------------

def test_load_registry_rejects_malformed_entry(tmp_path):
    reg = tmp_path / "r.yaml"
    reg.write_text("sources:\n  - id: bad\n    name: missing trust fields\n")
    with pytest.raises(ValueError):
        load_source_registry(reg)


# --- The re-gating spine --------------------------------------------------

def test_regating_flips_pass_to_blocked_when_source_revoked():
    # A record that passes today must fail once its source is revoked - proving
    # the gate is a pure function of (block, current registry), not one-shot.
    block = make_block()
    assert gate_provenance(block, REGISTRY).verdict is Verdict.PASS

    revoked = load_source_registry(REGISTRY_PATH)
    revoked["ingest-a"] = {**revoked["ingest-a"], "status": "revoked"}
    result = gate_provenance(block, revoked)
    assert result.verdict is Verdict.BLOCKED
    assert any("not active" in r for r in result.reasons)


# --- Batch ----------------------------------------------------------------

def test_gate_batch_summarizes_and_never_admits_silently():
    blocks = [
        make_block(record_id="ok"),
        make_block(record_id="bad-license", license="GPL-3.0"),
        {"record_id": "incomplete"},  # missing almost everything
    ]
    report = gate_batch(blocks, REGISTRY)
    assert not report.admits_all
    assert [r.record_id for r in report.passed] == ["ok"]
    assert [r.record_id for r in report.blocked] == ["bad-license"]
    assert [r.record_id for r in report.unverifiable] == ["incomplete"]
    assert report.headline == "P1: 1 admitted, 1 blocked, 1 unverifiable"


def test_empty_batch_does_not_admit_all():
    # Regression: "admit all" of nothing is not a green light.
    assert gate_batch([], REGISTRY).admits_all is False


def test_gate_batch_isolates_a_bad_record():
    # A non-dict element must not abort the whole batch.
    report = gate_batch([make_block(record_id="ok"), 12345], REGISTRY)
    assert [r.record_id for r in report.passed] == ["ok"]
    assert len(report.unverifiable) == 1
