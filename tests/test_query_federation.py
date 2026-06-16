"""Tests for query/find and federation (cross-party comparison)."""

from __future__ import annotations

from authorship import Imprinter, Ledger, federate, query_records
from authorship.provenance import SOURCE_MIRROR

A = "the first original idea, authored and recorded by one party"
B = "a second distinct idea about something else entirely different"


# --- query / find ----------------------------------------------------------

def _populated(tmp_path):
    imp = Imprinter(Ledger(tmp_path / "l.jsonl"))
    imp.imprint(text=A, author="anise", title="A", artifact_id="a", source="author",
                info_type="text")
    imp.imprint(text="print('x')", author="anise", title="code", artifact_id="c",
                source="author", info_type="code")
    imp.imprint(text="a reflection", author="anise", title="M", artifact_id="m",
                source=SOURCE_MIRROR, source_actor="claude", parents=["a"])
    return imp


def test_query_by_source(tmp_path):
    imp = _populated(tmp_path)
    assert [r.id for r in query_records(imp.ledger, source="author")] == ["a", "c"]
    assert [r.id for r in query_records(imp.ledger, source=SOURCE_MIRROR)] == ["m"]


def test_query_by_info_type(tmp_path):
    imp = _populated(tmp_path)
    assert [r.id for r in query_records(imp.ledger, info_type="code")] == ["c"]


def test_query_combines_filters(tmp_path):
    imp = _populated(tmp_path)
    recs = query_records(imp.ledger, author="anise", info_type="text")
    assert [r.id for r in recs] == ["a"]


def test_query_no_match_is_empty(tmp_path):
    imp = _populated(tmp_path)
    assert query_records(imp.ledger, author="nobody") == []


# --- federation ------------------------------------------------------------

def test_shared_unique_split(tmp_path):
    mine = Imprinter(Ledger(tmp_path / "mine.jsonl"))
    theirs = Imprinter(Ledger(tmp_path / "theirs.jsonl"))
    mine.imprint(text=A, author="anise", title="A", artifact_id="a")       # shared
    mine.imprint(text=B, author="anise", title="B", artifact_id="b")       # only mine
    theirs.imprint(text=A, author="anise", title="A", artifact_id="a")     # shared (same author)
    theirs.imprint(text="their own thing", author="rivera", title="T", artifact_id="t")
    diff = federate(mine.ledger, theirs.ledger)
    assert len(diff.shared) == 1
    assert diff.only_local == ["b"] and diff.only_remote == ["t"]
    assert diff.contested == []                 # same author -> not contested


def test_contested_authorship_and_priority(tmp_path):
    mine = Imprinter(Ledger(tmp_path / "mine.jsonl"))
    theirs = Imprinter(Ledger(tmp_path / "theirs.jsonl"))
    # the SAME content, claimed by two different authors at different times
    mine.imprint(text=A, author="anise", title="A", artifact_id="a",
                 recorded_at="2026-05-01T00:00:00+00:00")
    theirs.imprint(text=A, author="rivera", title="A", artifact_id="a",
                   recorded_at="2026-06-01T00:00:00+00:00")
    diff = federate(mine.ledger, theirs.ledger)
    assert len(diff.contested) == 1
    item = diff.contested[0]
    assert item.local_author == "anise" and item.remote_author == "rivera"
    assert item.first == "local"                # anise recorded it first ("mine first")


def test_federate_summary_names_the_contest(tmp_path):
    mine = Imprinter(Ledger(tmp_path / "mine.jsonl"))
    theirs = Imprinter(Ledger(tmp_path / "theirs.jsonl"))
    mine.imprint(text=A, author="anise", title="A", artifact_id="a",
                 recorded_at="2026-05-01T00:00:00+00:00")
    theirs.imprint(text=A, author="rivera", title="A", artifact_id="a",
                   recorded_at="2026-06-01T00:00:00+00:00")
    s = federate(mine.ledger, theirs.ledger).summary
    assert "contested" in s and "claimed first locally" in s
