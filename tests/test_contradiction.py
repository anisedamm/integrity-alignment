"""Tests for declared contradictions: attested forks that contest two pieces."""

from __future__ import annotations

import pytest

from authorship import (
    Imprinter,
    Ledger,
    alignment_of,
    assess_truth,
    corpus_coherence,
    disputed_ids,
)

P = "the score threshold should sit at zero point five for this model"
Q = "the score threshold should sit at zero point nine for this model"


def _imp(tmp_path):
    return Imprinter(Ledger(tmp_path / "l.jsonl"))


def _frame(ledger_ids):
    return {"elements": [{"id": "e1", "resolved_by": list(ledger_ids), "requires": []}]}


def test_dispute_is_an_attested_chained_record(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=P, author="x", title="P", artifact_id="p")
    imp.imprint(text=Q, author="y", title="Q", artifact_id="q")
    imp.dispute(a_id="p", b_id="q", author="z", reason="they set different thresholds")
    assert imp.ledger.verify().ok                 # the dispute kept the chain intact
    assert disputed_ids(imp.ledger) == {"p", "q"}


def test_dispute_requires_existing_records(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=P, author="x", title="P", artifact_id="p")
    with pytest.raises(ValueError):
        imp.dispute(a_id="p", b_id="nope", author="z", reason="x")


def test_dispute_needs_two_distinct_records(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=P, author="x", title="P", artifact_id="p")
    with pytest.raises(ValueError):
        imp.dispute(a_id="p", b_id="p", author="z", reason="self")


def test_contested_pieces_leave_the_coherent_picture(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=P, author="x", title="P", artifact_id="p")
    imp.imprint(text=Q, author="y", title="Q", artifact_id="q")
    frame = _frame(["p", "q"])
    assert assess_truth(imp.ledger, frame).picture == 1      # e1 resolved before dispute
    imp.dispute(a_id="p", b_id="q", author="z", reason="conflict")
    assert assess_truth(imp.ledger, frame).picture == 0      # both contested -> not held


def test_contested_pieces_drop_from_corpus_coherence(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=P, author="x", title="P", artifact_id="p")
    imp.imprint(text=Q, author="y", title="Q", artifact_id="q")
    imp.imprint(text="an unrelated standalone note", author="x", title="N", artifact_id="n")
    assert corpus_coherence(imp.ledger).pieces == 3
    imp.dispute(a_id="p", b_id="q", author="z", reason="conflict")
    assert corpus_coherence(imp.ledger).pieces == 1          # only 'n' remains held


def test_dispute_collapses_alignment_truth(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=P, author="x", title="P", artifact_id="p")
    imp.imprint(text=P, author="y", title="P2", artifact_id="p2")   # corroborates p
    assert alignment_of("p", imp.ledger).truth > 0.0
    imp.dispute(a_id="p", b_id="p2", author="z", reason="conflict")
    a = alignment_of("p", imp.ledger)
    assert a.contradicted is True and a.truth == 0.0


def test_resolving_the_fork_restores_standing(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=P, author="x", title="P", artifact_id="p")
    imp.imprint(text=Q, author="y", title="Q", artifact_id="q")
    imp.dispute(a_id="p", b_id="q", author="z", reason="conflict")
    assert disputed_ids(imp.ledger) == {"p", "q"}
    imp.retract(target_id="q", author="y", reason="conceded")  # resolve the fork
    assert disputed_ids(imp.ledger) == set()                   # dispute no longer active
