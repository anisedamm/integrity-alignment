"""Tests for the infringement monitor (reverse-P2 enforcement)."""

from __future__ import annotations

from integrity_pipeline import scan_for_infringement

WORK = "the quick brown fox jumps over the lazy dog by the old river bank"
PROTECTED = {
    "thy-1": WORK,
    "thy-2": "machine learning models require large amounts of training data to do well",
}


def test_unrelated_external_text_has_no_matches():
    report = scan_for_infringement("a note about gardening tomatoes and basil in spring", PROTECTED)
    assert report.matches == []
    assert report.candidates == []


def test_verbatim_unacknowledged_reproduction_is_a_candidate():
    external = f"Here is some filler. {WORK}. And more filler afterwards."
    report = scan_for_infringement(external, PROTECTED)
    assert len(report.matches) == 1
    m = report.matches[0]
    assert m.protected_record_id == "thy-1"
    assert m.similarity >= 0.5
    assert "candidate" in m.hint
    assert report.candidates  # surfaced for review


def test_quoted_reproduction_is_classified_as_acknowledged():
    external = f'As Anise Damm wrote, "{WORK}", which I cite with attribution.'
    report = scan_for_infringement(external, PROTECTED)
    assert len(report.matches) == 1
    assert report.matches[0].acknowledged_fraction >= 0.5
    assert "acknowledged" in report.matches[0].hint
    assert report.candidates == []  # cited use is not flagged for review


def test_threshold_is_respected():
    external = "the quick brown fox went home"  # only a small slice overlaps
    assert scan_for_infringement(external, PROTECTED, threshold=0.9).matches == []


def test_matches_are_sorted_most_similar_first():
    external = f"{WORK}. Also: machine learning models require large amounts of training data to do well."
    report = scan_for_infringement(external, PROTECTED, threshold=0.3)
    sims = [m.similarity for m in report.matches]
    assert sims == sorted(sims, reverse=True)
    assert len(report.matches) == 2


def test_headline_states_copies_not_proven():
    report = scan_for_infringement(f"x {WORK} y", PROTECTED)
    assert "not proven" in report.headline
