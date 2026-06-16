"""Tests for revocation: retraction records and transitive resweep taint."""

from __future__ import annotations

import pytest

from authorship import Imprinter, Ledger, assess_novelty, build_manifest, resweep

TEXT = "an original framework idea by the author about proxies and integrity"


def _imp(tmp_path) -> Imprinter:
    return Imprinter(Ledger(tmp_path / "ledger.jsonl"))


def _chain(imp):
    """parent -> child -> grandchild lineage."""
    imp.imprint(text=TEXT, author="anise.damm", title="Parent", artifact_id="parent")
    imp.derive(text=TEXT + " extended once", author="anise.damm", title="Child",
               artifact_id="child", parents=["parent"])
    imp.derive(text=TEXT + " extended twice", author="anise.damm", title="Grandchild",
               artifact_id="grandchild", parents=["child"])


def test_clean_when_nothing_retracted(tmp_path):
    imp = _imp(tmp_path)
    _chain(imp)
    assert resweep(imp.ledger).clean


def test_retraction_is_itself_a_chained_record(tmp_path):
    imp = _imp(tmp_path)
    _chain(imp)
    imp.retract(target_id="parent", author="anise.damm", reason="data withdrawn")
    assert imp.ledger.verify().ok                      # retraction kept the chain intact


def test_retracting_unknown_record_refused(tmp_path):
    imp = _imp(tmp_path)
    _chain(imp)
    with pytest.raises(ValueError):
        imp.retract(target_id="nope", author="a", reason="x")


def test_taint_propagates_transitively(tmp_path):
    imp = _imp(tmp_path)
    _chain(imp)
    imp.retract(target_id="parent", author="anise.damm", reason="source lost rights")
    report = resweep(imp.ledger)
    assert report.retracted == ["parent"]
    assert set(report.tainted) == {"child", "grandchild"}   # whole lineage tainted
    assert report.status("parent") == "retracted"
    assert report.status("child") == "tainted"
    assert report.status("grandchild") == "tainted"


def test_sibling_lineage_unaffected(tmp_path):
    imp = _imp(tmp_path)
    _chain(imp)
    imp.imprint(text=TEXT + " unrelated work", author="anise.damm",
                title="Other", artifact_id="other")
    imp.retract(target_id="parent", author="anise.damm", reason="x")
    assert resweep(imp.ledger).status("other") == "active"


def test_attribute_reports_retracted_status(tmp_path):
    imp = _imp(tmp_path)
    _chain(imp)
    imp.retract(target_id="parent", author="anise.damm", reason="x")
    ans = imp.attribute(TEXT)                            # matches the parent verbatim
    assert ans.status == "retracted"
    assert "RETRACTED" in ans.report


def test_retraction_records_do_not_pollute_recognition(tmp_path):
    # A retraction's reason text must not be treated as an authored work.
    imp = _imp(tmp_path)
    reason = "this exact phrase appears as both work and retraction reason here"
    imp.imprint(text=reason, author="a", title="W", artifact_id="w")
    imp.retract(target_id="w", author="a", reason=reason)
    ids = [c.record_id for c in imp.recogniser.recognise(reason).candidates]
    assert ids == ["w"]                                  # the retraction is excluded


def test_retraction_records_excluded_from_novelty(tmp_path):
    imp = _imp(tmp_path)
    reason = "novel phrase one two three four five six seven eight nine ten"
    imp.imprint(text="something else entirely unrelated to the reason", author="a",
                title="W", artifact_id="w")
    imp.retract(target_id="w", author="a", reason=reason)
    # The reason text is novel because the only record carrying it is a retraction.
    assert assess_novelty(reason, imp.ledger).verdict == "NOVEL"


def test_manifest_shows_standing(tmp_path):
    imp = _imp(tmp_path)
    _chain(imp)
    imp.retract(target_id="parent", author="anise.damm", reason="withdrawn")
    m = build_manifest(imp.ledger, generated_at="t")
    assert "retracted" in m and "tainted" in m


def test_manifest_shows_accrued_alignment_column(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="anise.damm", title="W", artifact_id="w")
    imp.imprint(text=TEXT, author="other.author", title="W2", artifact_id="w2")  # corroborates w
    m = build_manifest(imp.ledger, generated_at="t")
    assert "| align |" in m              # the column exists
    # w is corroborated by a distinct author -> non-zero alignment shown
    w_row = next(line for line in m.splitlines() if "`w`" in line and "`w2`" not in line)
    assert "0.50/0" in w_row or "0.50/" in w_row
