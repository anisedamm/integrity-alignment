"""Tests for truth-as-coherence: the assembled picture, grounded threads, one web."""

from __future__ import annotations

import json
from pathlib import Path

from authorship import Imprinter, Ledger, assess_truth, marginal_contribution

REPO_FRAME = Path(__file__).resolve().parents[1] / "truth_frame.json"


def _imp(tmp_path):
    return Imprinter(Ledger(tmp_path / "l.jsonl"))


def _frame(elements, contradictions=None):
    return {"elements": elements, "contradictions": contradictions or []}


def test_only_placed_elements_are_the_picture(tmp_path):
    # An element with no held piece behind it is NOT a gap counted against us;
    # it is simply not part of the current picture.
    imp = _imp(tmp_path)
    imp.imprint(text="piece a", author="x", title="A", artifact_id="a")
    frame = _frame([
        {"id": "e1", "resolved_by": ["a"], "requires": []},
        {"id": "e2", "resolved_by": [], "requires": []},   # nothing placed -> not counted
    ])
    state = assess_truth(imp.ledger, frame)
    assert state.picture == 1                  # the picture currently is 1 coherent element
    assert state.coherence == 1.0             # of what is placed, all coheres
    assert state.coherent == ["e1"]


def test_a_conclusion_without_its_premise_does_not_cohere(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text="conclusion piece", author="x", title="C", artifact_id="c")
    frame = _frame([
        {"id": "e1", "resolved_by": [], "requires": []},        # premise not placed
        {"id": "e2", "resolved_by": ["c"], "requires": ["e1"]},  # conclusion placed
    ])
    state = assess_truth(imp.ledger, frame)
    assert state.picture == 0                  # the conclusion is ungrounded
    assert "e2" in state.ungrounded
    assert state.coherence == 0.0


def test_contradiction_contests_the_element(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text="claim p", author="x", title="P", artifact_id="p")
    imp.imprint(text="claim q", author="y", title="Q", artifact_id="q")
    frame = _frame(
        [{"id": "e1", "resolved_by": ["p", "q"], "requires": []}],
        contradictions=[["p", "q"]],
    )
    state = assess_truth(imp.ledger, frame)
    assert state.picture == 0
    assert state.contested == ["e1"]


def test_connectedness_one_web_vs_fragments(tmp_path):
    imp = _imp(tmp_path)
    for rid in ("a", "b", "c"):
        imp.imprint(text=f"piece {rid}", author="x", title=rid, artifact_id=rid)
    # e1<-e2 form one thread; e3 is a coherent but disconnected fragment
    frame = _frame([
        {"id": "e1", "resolved_by": ["a"], "requires": []},
        {"id": "e2", "resolved_by": ["b"], "requires": ["e1"]},
        {"id": "e3", "resolved_by": ["c"], "requires": []},
    ])
    state = assess_truth(imp.ledger, frame)
    assert state.picture == 3
    assert state.largest_web == 2              # e1-e2 connected; e3 alone
    assert state.fragments == ["e3"]
    assert state.connectedness < 1.0


def test_marginal_is_coherent_elements_resting_on_a_piece(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text="premise", author="x", title="A", artifact_id="a")
    imp.imprint(text="conclusion", author="x", title="B", artifact_id="b")
    frame = _frame([
        {"id": "e1", "resolved_by": ["a"], "requires": []},
        {"id": "e2", "resolved_by": ["b"], "requires": ["e1"]},
    ])
    # removing the premise piece collapses both its element and the conclusion
    assert marginal_contribution("a", imp.ledger, frame) == 2
    assert marginal_contribution("b", imp.ledger, frame) == 1


def test_retracted_piece_leaves_the_picture(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text="piece a", author="x", title="A", artifact_id="a")
    frame = _frame([{"id": "e1", "resolved_by": ["a"], "requires": []}])
    assert assess_truth(imp.ledger, frame).picture == 1
    imp.retract(target_id="a", author="x", reason="withdrawn")
    assert assess_truth(imp.ledger, frame).picture == 0


def test_repo_frame_is_a_coherent_fragment_not_the_whole():
    ledger = Ledger(Path(__file__).resolve().parents[1] / "authorship_ledger.jsonl")
    state = assess_truth(ledger, json.loads(REPO_FRAME.read_text()))
    assert state.picture == 9                  # the framework's own evolution is now in the picture
    assert state.coherence == 1.0             # they hold together
    assert state.connectedness == 1.0         # as one web
    assert "absolute-external-time" not in state.coherent   # unplaced, not a gap
    # the capstone elements (the framework recording its own evolution) cohere
    assert {"checks-become-gates", "corroboration-stays-independent",
            "the-open-edge"} <= set(state.coherent)
