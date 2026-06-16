"""Tests for the one-call ledger audit (chain + standing + manifest freshness)."""

from __future__ import annotations

from authorship import Imprinter, Ledger, Signer, audit_ledger, write_manifest

TEXT = "an original framework idea, authored by the owner, about integrity"


def _imp(tmp_path):
    return Imprinter(Ledger(tmp_path / "ledger.jsonl"))


def test_clean_audit_with_current_manifest(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="anise.damm", title="W", artifact_id="w")
    man = tmp_path / "MANIFEST.md"
    write_manifest(imp.ledger, man)
    report = audit_ledger(imp.ledger, manifest_path=man)
    assert report.ok
    assert report.chain.ok and report.manifest_current is True
    assert report.standing.clean


def test_audit_detects_stale_manifest(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="a", title="W", artifact_id="w")
    man = tmp_path / "MANIFEST.md"
    write_manifest(imp.ledger, man)               # manifest matches one record
    imp.imprint(text=TEXT + " more", author="a", title="W2", artifact_id="w2")  # ledger grows
    report = audit_ledger(imp.ledger, manifest_path=man)
    assert report.manifest_current is False        # head hash no longer matches
    assert not report.ok


def test_audit_no_manifest_is_not_a_failure(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="a", title="W", artifact_id="w")
    report = audit_ledger(imp.ledger, manifest_path=tmp_path / "nope.md")
    assert report.manifest_current is None and report.ok


def test_audit_reports_retraction_standing_without_failing(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="a", title="W", artifact_id="w")
    imp.retract(target_id="w", author="a", reason="withdrawn")
    report = audit_ledger(imp.ledger)
    assert not report.standing.clean               # a retraction is on file
    assert report.ok                               # but that is legitimate, not a failure


def test_audit_pins_identity_and_flags_foreign_signature(tmp_path):
    imp = _imp(tmp_path)
    me = Signer.generate()
    imp.imprint(text=TEXT, author="a", title="W", artifact_id="w", signer=me)
    assert audit_ledger(imp.ledger, expected_public_key=me.public_key_hex).ok
    other = Signer.generate()
    assert not audit_ledger(imp.ledger, expected_public_key=other.public_key_hex).ok
