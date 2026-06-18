"""Tests for the frontier - the open edge of the picture and of the concept lattice.

The frontier describes what `assess_truth` rightly drops (an unplaced element is not
a gap), and the concept lattice's outer rim (its deepest leaves). Both are read from
the AUTHORED maps and never gate or change the truth measure.
"""

from __future__ import annotations

from pathlib import Path

from authorship import (
    Imprinter,
    Ledger,
    assess_truth,
    from_mapping,
    frontier,
    load_frame,
    load_units,
)
from authorship.__main__ import main

REPO = Path(__file__).resolve().parents[1]

# a -> b -> c(open) -> d(open): c's ground holds (b coheres); d rests on the open c.
FRAME = {
    "elements": [
        {"id": "a", "question": "A?", "resolved_by": ["r1"], "requires": []},
        {"id": "b", "question": "B?", "resolved_by": ["r2"], "requires": ["a"]},
        {"id": "c", "question": "C? (open, at the edge)", "resolved_by": [], "requires": ["b"]},
        {"id": "d", "question": "D? (open, beyond)", "resolved_by": [], "requires": ["c"]},
    ]
}

DIAMOND = {
    "domain": "test",
    "units": [
        {"id": "a", "name": "A", "requires": []},
        {"id": "b", "name": "B", "requires": ["a"]},
        {"id": "c", "name": "C", "requires": ["a"]},
        {"id": "d", "name": "D", "requires": ["b", "c"]},
    ],
}


def _ledger_with_a_and_b(tmp_path):
    imp = Imprinter(Ledger(tmp_path / "l.jsonl"))
    imp.imprint(text="grounds element a", author="one", title="R1", artifact_id="r1", source="author")
    imp.imprint(text="grounds element b", author="two", title="R2", artifact_id="r2", source="author")
    return imp.ledger


# --- the picture frontier (truth frame) -----------------------------------

def test_open_element_with_cohering_ground_is_at_the_edge(tmp_path):
    led = _ledger_with_a_and_b(tmp_path)
    fr = frontier(led, FRAME)
    assert [e.id for e in fr.at_edge] == ["c"]
    edge = fr.at_edge[0]
    assert edge.depth == 2 and edge.rests_on == ["b"] and edge.reachable is True


def test_open_element_resting_on_open_ground_is_beyond(tmp_path):
    led = _ledger_with_a_and_b(tmp_path)
    fr = frontier(led, FRAME)
    assert [e.id for e in fr.beyond] == ["d"]
    far = fr.beyond[0]
    assert far.depth == 3 and far.reachable is False


def test_placed_elements_are_not_on_the_frontier(tmp_path):
    led = _ledger_with_a_and_b(tmp_path)
    fr = frontier(led, FRAME)
    ids = {e.id for e in fr.at_edge + fr.beyond}
    assert "a" not in ids and "b" not in ids        # already in the picture


def test_frontier_does_not_change_the_truth_measure(tmp_path):
    led = _ledger_with_a_and_b(tmp_path)
    before = assess_truth(led, FRAME)
    frontier(led, FRAME)                              # purely descriptive
    after = assess_truth(led, FRAME)
    assert before.picture == after.picture == 2       # a and b cohere; the frontier is not counted


def test_repo_frame_surfaces_absolute_time_at_the_edge():
    led = Ledger(REPO / "authorship_ledger.jsonl")
    fr = frontier(led, load_frame(REPO / "truth_frame.json"))
    edge = next(e for e in fr.at_edge if e.id == "absolute-external-time")
    assert edge.depth == 2
    assert edge.rests_on == ["how-authorship-is-proven"] and edge.reachable is True


# --- the concept lattice frontier (depth lattice folded in) ----------------

def test_concept_frontier_is_the_leaves_deepest_first():
    alg = from_mapping(DIAMOND)
    assert alg.frontier() == [("d", 2)]              # the single tip, at depth 2


def test_repo_concept_frontier_deepest_tips():
    alg = load_units(REPO / "concept_units.json")
    fr = alg.frontier()
    assert fr[0][1] == 7                             # deepest tips first
    ids = [u for u, _ in fr]
    assert {"quadratic-formula", "system-linear", "quadratic-factoring"} <= set(ids)
    assert set(ids) == set(alg.leaves())            # the frontier is exactly the leaves


# --- the CLI: a standalone subcommand AND a flag ---------------------------

def test_cli_frontier_subcommand_shows_both_frontiers(capsys):
    rc = main(["--ledger", str(REPO / "authorship_ledger.jsonl"), "frontier",
               "--frame", str(REPO / "truth_frame.json"),
               "--units", str(REPO / "concept_units.json")])
    out = capsys.readouterr().out
    assert rc == 0
    assert "absolute-external-time" in out                       # picture frontier
    assert "the furthest tips" in out and "quadratic-formula" in out  # concept frontier folded in


def test_cli_truth_frontier_flag(capsys):
    rc = main(["--ledger", str(REPO / "authorship_ledger.jsonl"), "truth",
               "--frontier", "--frame", str(REPO / "truth_frame.json")])
    out = capsys.readouterr().out
    assert rc == 0
    assert "absolute-external-time" in out
    assert "concept-lattice edge too" in out                     # points to the subcommand
