"""Tests for truth-as-completeness: proportional, aligned, thread-aware, neutral."""

from __future__ import annotations

from pathlib import Path

from authorship import Imprinter, Ledger, assess_truth, marginal_contribution

REPO_FRAME = Path(__file__).resolve().parents[1] / "truth_frame.json"


def _imp(tmp_path):
    return Imprinter(Ledger(tmp_path / "l.jsonl"))


def _frame(elements, contradictions=None):
    return {"elements": elements, "contradictions": contradictions or []}


def test_truth_is_proportional_not_absolute(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text="piece a", author="x", title="A", artifact_id="a")
    frame = _frame([
        {"id": "e1", "resolved_by": ["a"], "requires": []},
        {"id": "e2", "resolved_by": [], "requires": []},   # open piece, no resolver
    ])
    state = assess_truth(imp.ledger, frame)
    assert state.completeness == 0.5          # half the known frame, not 1
    assert state.held_elements == ["e1"]
    assert state.unresolved == ["e2"]


def test_thread_requires_its_premises(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text="conclusion piece", author="x", title="C", artifact_id="c")
    # e2 depends on e1, but e1 has no held resolver -> the thread does not hold
    frame = _frame([
        {"id": "e1", "resolved_by": [], "requires": []},
        {"id": "e2", "resolved_by": ["c"], "requires": ["e1"]},
    ])
    state = assess_truth(imp.ledger, frame)
    assert "e2" not in state.held_elements    # a conclusion needs its premises
    assert state.completeness == 0.0


def test_contradiction_contests_and_holds_no_truth(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text="claim p", author="x", title="P", artifact_id="p")
    imp.imprint(text="claim q", author="y", title="Q", artifact_id="q")
    frame = _frame(
        [{"id": "e1", "resolved_by": ["p", "q"], "requires": []}],
        contradictions=[["p", "q"]],
    )
    state = assess_truth(imp.ledger, frame)
    assert state.held_elements == []          # a forked thread holds no definitive truth
    assert state.contested == ["e1"]


def test_marginal_does_this_get_closer_to_one(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text="piece a", author="x", title="A", artifact_id="a")
    imp.imprint(text="piece b", author="x", title="B", artifact_id="b")
    frame = _frame([
        {"id": "e1", "resolved_by": ["a"], "requires": []},
        {"id": "e2", "resolved_by": ["b"], "requires": []},
    ])
    assert marginal_contribution("a", imp.ledger, frame) > 0   # advances the frame
    # a record that resolves nothing in the frame does not advance it
    imp.imprint(text="unused piece", author="x", title="U", artifact_id="u")
    assert marginal_contribution("u", imp.ledger, frame) == 0.0


def test_retracted_piece_stops_counting(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text="piece a", author="x", title="A", artifact_id="a")
    frame = _frame([{"id": "e1", "resolved_by": ["a"], "requires": []}])
    assert assess_truth(imp.ledger, frame).completeness == 1.0
    imp.retract(target_id="a", author="x", reason="withdrawn")
    assert assess_truth(imp.ledger, frame).completeness == 0.0   # held truth recedes


def test_repo_frame_is_partial_and_honest():
    # The shipped frame leaves the absolute-external-time element open (OTS is
    # network-gated), so the repo's own truth is high but deliberately below 1.
    ledger = Ledger(Path(__file__).resolve().parents[1] / "authorship_ledger.jsonl")
    state = assess_truth(ledger, __import__("json").loads(REPO_FRAME.read_text()))
    assert 0.0 < state.completeness < 1.0
    assert "absolute-external-time" in state.unresolved
