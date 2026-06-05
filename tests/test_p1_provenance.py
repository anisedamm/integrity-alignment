"""Tests for P1 - the provenance gate (PASS / BLOCKED / UNVERIFIABLE)."""

from __future__ import annotations

from pathlib import Path

import pytest

from integrity_pipeline import (
    gate_provenance,
    gate_batch,
    Verdict,
    load_source_registry,
)

REGISTRY_PATH = Path(__file__).resolve().parents[1] / "trusted_source_registry.yaml"
REGISTRY = load_source_registry(REGISTRY_PATH)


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


# --- PASS -----------------------------------------------------------------

def test_pass_clean_public_record():
    result = gate_provenance(make_block(), REGISTRY)
    assert result.verdict is Verdict.PASS
    assert result.passed
    assert result.reasons == []


def test_pass_restricted_with_authorization_consent_and_signature():
    block = make_block(
        source_id="partner-feed-x",
        access_class="restricted",
        acquisition_method="partner_feed",
        license="proprietary",
        authorization_ref="contract-42",
        consent_ref="consent-7",
        provenance_signature="sig:valid",
    )
    assert gate_provenance(block, REGISTRY).verdict is Verdict.PASS


# --- UNVERIFIABLE (cannot be evaluated; never a pass) ---------------------

def test_unverifiable_when_required_field_missing():
    block = make_block()
    del block["license"]
    result = gate_provenance(block, REGISTRY)
    assert result.verdict is Verdict.UNVERIFIABLE
    assert "missing" in result.reasons[0]


def test_unverifiable_when_field_blank_or_na():
    # An empty/n-a required field is as unevaluable as an absent one.
    assert gate_provenance(make_block(integrity_digest=""), REGISTRY).verdict is Verdict.UNVERIFIABLE
    assert gate_provenance(make_block(record_id="n/a"), REGISTRY).verdict is Verdict.UNVERIFIABLE


def test_unverifiable_on_malformed_access_class():
    result = gate_provenance(make_block(access_class="semi-public"), REGISTRY)
    assert result.verdict is Verdict.UNVERIFIABLE


# --- BLOCKED (affirmatively disallowed) -----------------------------------

def test_blocked_unknown_source():
    result = gate_provenance(make_block(source_id="who-dis"), REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert "unknown source" in result.reasons[0]


def test_blocked_revoked_source():
    block = make_block(
        source_id="legacy-crawl", acquisition_method="public_crawl", license="CC-BY-4.0"
    )
    result = gate_provenance(block, REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert any("not active" in r for r in result.reasons)


def test_blocked_access_class_claim_mismatch():
    # Claims public, but the registry says partner-feed-x is restricted.
    block = make_block(source_id="partner-feed-x", access_class="public")
    result = gate_provenance(block, REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert any("access_class claim" in r for r in result.reasons)


def test_blocked_private_without_authorization():
    block = make_block(
        source_id="partner-feed-x",
        access_class="restricted",
        acquisition_method="partner_feed",
        authorization_ref="n/a",  # missing authorization for a non-public source
        consent_ref="consent-7",
        provenance_signature="sig:valid",
    )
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
    block = make_block(
        source_id="partner-feed-x",
        access_class="restricted",
        acquisition_method="partner_feed",
        authorization_ref="contract-42",
        consent_ref="n/a",  # source requires consent
        provenance_signature="sig:valid",
    )
    result = gate_provenance(block, REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert any("consent" in r for r in result.reasons)


def test_blocked_authenticity_failure():
    block = make_block(
        source_id="partner-feed-x",
        access_class="restricted",
        acquisition_method="partner_feed",
        authorization_ref="contract-42",
        consent_ref="consent-7",
        provenance_signature="INVALID",  # signature fails to verify
    )
    result = gate_provenance(block, REGISTRY)
    assert result.verdict is Verdict.BLOCKED
    assert any("authenticity" in r for r in result.reasons)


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


# --- The re-gating spine --------------------------------------------------

def test_regating_flips_pass_to_blocked_when_source_revoked():
    # A record that passes today must fail once its source is revoked - proving
    # the gate is a pure function of (block, current registry), not one-shot.
    block = make_block()
    assert gate_provenance(block, REGISTRY).verdict is Verdict.PASS

    revoked_registry = load_source_registry(REGISTRY_PATH)
    revoked_registry["ingest-a"] = {**revoked_registry["ingest-a"], "status": "revoked"}
    result = gate_provenance(block, revoked_registry)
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
