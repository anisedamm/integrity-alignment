"""Tests for lineage tracing: ancestors and descendants of a record."""

from __future__ import annotations

import pytest

from authorship import Imprinter, Ledger, lineage_trace

TEXT = "a foundational idea about proxies, integrity, and aligned threads of truth"


def _chain(tmp_path):
    imp = Imprinter(Ledger(tmp_path / "l.jsonl"))
    imp.imprint(text=TEXT, author="x", title="Root", artifact_id="root")
    imp.derive(text=TEXT + " a", author="x", title="C1", artifact_id="c1", parents=["root"])
    imp.derive(text=TEXT + " b", author="x", title="C2", artifact_id="c2", parents=["c1"])
    return imp


def test_origin_has_no_ancestors_but_full_descendants(tmp_path):
    imp = _chain(tmp_path)
    t = lineage_trace(imp.ledger, "root")
    assert t.is_origin and not t.ancestors
    assert t.descendants == ["c1", "c2"]      # the whole thread that rests on it
    assert t.children == ["c1"]


def test_leaf_rests_on_the_whole_thread(tmp_path):
    imp = _chain(tmp_path)
    t = lineage_trace(imp.ledger, "c2")
    assert t.is_leaf and not t.descendants
    assert t.ancestors == ["c1", "root"]      # the thread it stands on
    assert t.parents == ["c1"]


def test_middle_has_both_sides(tmp_path):
    imp = _chain(tmp_path)
    t = lineage_trace(imp.ledger, "c1")
    assert t.ancestors == ["root"] and t.descendants == ["c2"]


def test_unknown_record_raises(tmp_path):
    imp = _chain(tmp_path)
    with pytest.raises(KeyError):
        lineage_trace(imp.ledger, "nope")
