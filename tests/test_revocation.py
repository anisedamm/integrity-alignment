"""Tests for revocation: retraction records and transitive resweep taint."""

from __future__ import annotations

import pytest

from authorship import Imprinter, Ledger, resweep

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
