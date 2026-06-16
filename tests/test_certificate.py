"""Tests for portable single-artifact certificates."""

from __future__ import annotations

import copy

from authorship import (
    Imprinter,
    Ledger,
    Signer,
    build_certificate,
    verify_certificate,
)

TEXT = "an original idea worth proving on its own, independently of the ledger"


def _imp(tmp_path):
    return Imprinter(Ledger(tmp_path / "l.jsonl"))


def test_signed_certificate_verifies_standalone(tmp_path):
    imp = _imp(tmp_path)
    s = Signer.generate()
    imp.imprint(text=TEXT, author="anise", title="W", artifact_id="w", signer=s)
    cert = build_certificate(imp.ledger, "w")
    result = verify_certificate(cert)
    assert result.ok and result.signed and result.signature_valid


def test_certificate_checks_the_content(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="anise", title="W", artifact_id="w")
    cert = build_certificate(imp.ledger, "w")
    assert verify_certificate(cert, content=TEXT).content_matches is True
    bad = verify_certificate(cert, content="different content")
    assert not bad.ok and bad.content_matches is False


def test_altering_a_certificate_is_detected(tmp_path):
    imp = _imp(tmp_path)
    s = Signer.generate()
    imp.imprint(text=TEXT, author="anise", title="W", artifact_id="w", signer=s)
    cert = build_certificate(imp.ledger, "w")
    forged = copy.deepcopy(cert)
    forged["record"]["author"] = "impostor"     # tamper a field
    result = verify_certificate(forged)
    assert not result.ok and "altered" in result.detail


def test_certificate_pinned_to_a_key(tmp_path):
    imp = _imp(tmp_path)
    s = Signer.generate()
    imp.imprint(text=TEXT, author="anise", title="W", artifact_id="w", signer=s)
    cert = build_certificate(imp.ledger, "w")
    assert verify_certificate(cert, expected_public_key=s.public_key_hex).ok
    other = Signer.generate()
    bad = verify_certificate(cert, expected_public_key=other.public_key_hex)
    assert not bad.ok and "unexpected key" in bad.detail


def test_unsigned_certificate_is_integrity_only(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="anise", title="W", artifact_id="w")
    result = verify_certificate(build_certificate(imp.ledger, "w"))
    assert result.ok and not result.signed
    assert "identity not proven" in result.detail


def test_malformed_certificate_is_rejected():
    assert not verify_certificate({"format": "x", "record": {"bogus": 1}}).ok
