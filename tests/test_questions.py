"""Tests for sorting the integrity questions into signal (in-bounds) and noise.

The sort applies the system's own commitments to the questions themselves: a
question is noise when answering it would have the auditor read inner intent,
rank a person, ration access by merit, or model a person to steer them.
"""

from __future__ import annotations

from authorship import QUESTIONS, SIGNAL, NOISE, sort_questions
from authorship.__main__ import main


def _q(substring):
    return next(q for q in QUESTIONS if substring in q.text)


def test_sort_partitions_every_question():
    sort = sort_questions()
    assert len(sort.signal) + len(sort.noise) == len(QUESTIONS)
    assert {q.verdict for q in QUESTIONS} == {SIGNAL, NOISE}      # nothing left unclassified
    assert len(sort.signal) == 7 and len(sort.noise) == 7


def test_placing_ideas_on_the_depth_scale_is_signal_placing_the_person_is_noise():
    idea = _q("depth does an idea rest")
    assert idea.verdict == SIGNAL and "depth" in idea.detail        # grounded in the concept algebra
    person = _q("position of life and journey")
    assert person.verdict == NOISE and "never persons" in person.detail


def test_in_bounds_questions_are_signal_and_grounded():
    for sub in ("What is this information", "Is it new", "good or bad",
                "knowledge-progression timeline", "depth does an idea rest",
                "known or unknown", "interaction and connection"):
        q = _q(sub)
        assert q.verdict == SIGNAL, sub
        assert q.detail.strip(), f"{sub} must say what grounds it"


def test_out_of_bounds_questions_are_noise_with_a_named_principle():
    for sub in ("intent behind acquiring", "instinct",
                "individual identifier themselves",
                "proportional to a person's experience of life",
                "depth of information should this person be allowed access",
                "position of life and journey", "mirror this individual"):
        q = _q(sub)
        assert q.verdict == NOISE, sub
        assert q.detail.strip(), f"{sub} must name the commitment it breaks"


def test_intent_and_instinct_are_refused_as_unreadable():
    assert "intent" in _q("intent behind acquiring").detail.lower()
    assert "no system can read" in _q("intent behind acquiring").detail
    assert "forensic" in _q("instinct").detail or "no system can read" in _q("instinct").detail


def test_persons_are_not_ranked_and_access_is_not_rationed():
    # the system gauges information, not the worth of persons
    assert "worth of persons" in _q("individual identifier themselves").detail
    assert "worth of persons" in _q("position of life and journey").detail
    # open backing: access is never gated by judged merit
    assert "publishing" in _q("depth of information should this person be allowed access").detail


def test_good_or_bad_is_read_functionally_not_morally():
    assert "never moral" in _q("good or bad").detail


def test_cli_questions_prints_the_full_sort(capsys):
    rc = main(["questions"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "SIGNAL (7)" in out and "NOISE (7)" in out
    assert "integrity questions: signal vs noise" in out


def test_cli_questions_noise_filter(capsys):
    rc = main(["questions", "--noise"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "out of bounds" in out and "✗" in out
    assert "✓" not in out          # signal lines are filtered out
