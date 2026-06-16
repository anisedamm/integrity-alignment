"""Tests for alignment accrual: a piece earns truth as the corpus builds on it."""

from __future__ import annotations

from authorship import Imprinter, Ledger, alignment_of, history, snapshot, trend

FRAMEWORK = (
    "A status check is a proxy for correctness, not a verdict on truth. "
    "A threshold is an authored, calibrated construct: a compromise between "
    "an ideal of correctness and a reality of capability."
)


def _imp(tmp_path):
    return Imprinter(Ledger(tmp_path / "l.jsonl"))


def test_purpose_is_novelty_at_creation(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=FRAMEWORK, author="anise.damm", title="F", artifact_id="f")
    a = alignment_of("f", imp.ledger)
    assert a.purpose == 1.0          # nothing preceded it -> fully novel at creation
    assert a.truth == 0.0            # not yet corroborated by anyone else


def test_alignment_accrues_as_others_corroborate(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=FRAMEWORK, author="anise.damm", title="F", artifact_id="f")
    base = alignment_of("f", imp.ledger).value
    assert base == 0.0

    # another author derives from it -> first independent corroboration
    imp.derive(text=FRAMEWORK + " extended with new consequences", author="b.lee",
               title="Ext", artifact_id="ext", parents=["f"])
    after_one = alignment_of("f", imp.ledger)
    assert after_one.truth > 0.0
    assert after_one.value > base
    assert after_one.influence == 1
    assert after_one.corroborating_sources == ["b.lee"]

    # a third author independently restates it -> corroboration accrues further
    imp.imprint(text=FRAMEWORK, author="c.diaz", title="Restate", artifact_id="r")
    after_two = alignment_of("f", imp.ledger)
    assert after_two.value > after_one.value
    assert set(after_two.corroborating_sources) == {"b.lee", "c.diaz"}


def test_self_derivation_does_not_corroborate(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=FRAMEWORK, author="anise.damm", title="F", artifact_id="f")
    # same author building on their own work is influence, but not independent truth
    imp.derive(text=FRAMEWORK + " more by me", author="anise.damm",
               title="Mine2", artifact_id="m2", parents=["f"])
    a = alignment_of("f", imp.ledger)
    assert a.influence == 1
    assert a.corroborating_sources == []     # not independent -> truth does not rise
    assert a.truth == 0.0


def test_retraction_collapses_accrued_alignment(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=FRAMEWORK, author="anise.damm", title="F", artifact_id="f")
    imp.imprint(text=FRAMEWORK, author="b.lee", title="F2", artifact_id="f2")
    assert alignment_of("f", imp.ledger).truth > 0.0
    imp.retract(target_id="f", author="anise.damm", reason="withdrawn")
    assert alignment_of("f", imp.ledger).truth == 0.0   # contested -> no truth


def test_accrual_log_records_the_climb(tmp_path):
    imp = _imp(tmp_path)
    log = tmp_path / "alignment_log.jsonl"
    imp.imprint(text=FRAMEWORK, author="anise.damm", title="F", artifact_id="f")
    snapshot("f", imp.ledger, log, at="2026-06-16T00:00:00+00:00")
    imp.imprint(text=FRAMEWORK, author="b.lee", title="F2", artifact_id="f2")
    snapshot("f", imp.ledger, log, at="2026-06-17T00:00:00+00:00")
    pts = history("f", log)
    assert len(pts) == 2
    assert pts[0].value == 0.0 and pts[1].value > 0.0   # the climb is recorded
    assert "rose" in trend("f", log)
