"""Tests for corpus coherence: threads emerge from lineage + corroboration."""

from __future__ import annotations

from pathlib import Path

from authorship import Imprinter, Ledger, build_manifest, corpus_coherence

TEXT = "a foundational idea about proxies, integrity, and aligned threads of truth"


def _imp(tmp_path):
    return Imprinter(Ledger(tmp_path / "l.jsonl"))


def test_lineage_weaves_pieces_into_one_web(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="x", title="A", artifact_id="a")
    imp.derive(text=TEXT + " extended", author="x", title="B", artifact_id="b", parents=["a"])
    c = corpus_coherence(imp.ledger)
    assert c.pieces == 2
    assert c.components == 1 and c.coherence == 1.0   # lineage connects them
    assert c.isolated == []


def test_independent_corroboration_is_a_thread(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="x", title="A", artifact_id="a")
    imp.imprint(text=TEXT, author="y", title="A2", artifact_id="a2")  # distinct author, overlaps
    c = corpus_coherence(imp.ledger)
    assert c.components == 1 and c.coherence == 1.0   # corroboration weaves them


def test_an_unrelated_piece_is_an_island(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="x", title="A", artifact_id="a")
    imp.derive(text=TEXT + " more", author="x", title="B", artifact_id="b", parents=["a"])
    imp.imprint(text="the lighthouse keeper counted gulls over the empty pier at dawn",
                author="x", title="Sep", artifact_id="sep")   # no lineage, no overlap
    c = corpus_coherence(imp.ledger)
    assert c.pieces == 3
    assert c.largest_web == 2 and c.components == 2
    assert c.isolated == ["sep"]
    assert c.coherence < 1.0


def test_retracted_piece_drops_out_of_the_web(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="x", title="A", artifact_id="a")
    imp.imprint(text=TEXT, author="y", title="A2", artifact_id="a2")
    assert corpus_coherence(imp.ledger).pieces == 2
    imp.retract(target_id="a", author="x", reason="withdrawn")
    assert corpus_coherence(imp.ledger).pieces == 1   # held set shrinks


def test_manifest_reports_corpus_coherence(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="x", title="A", artifact_id="a")
    imp.derive(text=TEXT + " more", author="x", title="B", artifact_id="b", parents=["a"])
    imp.imprint(text="an unrelated island about lighthouses and gulls at dawn",
                author="x", title="Sep", artifact_id="sep")
    m = build_manifest(imp.ledger, generated_at="t")
    assert "corpus coherence" in m
    assert "islands: ['sep']" in m


def test_repo_corpus_coherence_is_honest():
    # Five held pieces: concept-units is woven into the framework web by lineage,
    # while the README has no lineage to the others, so it reads as an island here.
    ledger = Ledger(Path(__file__).resolve().parents[1] / "authorship_ledger.jsonl")
    c = corpus_coherence(ledger)
    assert c.pieces == 5
    assert "information-readme" in c.isolated
    assert 0.0 < c.coherence < 1.0
