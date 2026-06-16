"""Tests for per-information alignment = purpose x truth (descriptive, corpus-relative)."""

from __future__ import annotations

from authorship import Imprinter, Ledger, compute_alignment

FRAMEWORK = (
    "A status check is a proxy for correctness, not a verdict on truth. "
    "A threshold is an authored, calibrated construct: a compromise between "
    "an ideal of correctness and a reality of capability. Trust the gate only "
    "as far as you keep watching the gap between it and the goal it stands for."
)

PARAPHRASE = (
    "A status check stands in as a proxy for correctness; it is not a verdict "
    "on truth. Every threshold is an authored and calibrated construct - a "
    "compromise between the ideal of correctness and the reality of capability. "
    "Trust a gate only so far as you keep watching the gap to the goal it stands for."
)

UNRELATED = (
    "The harbour fog rolled in past midnight while the lighthouse keeper "
    "brewed coffee and counted the gulls wheeling over the empty pier."
)


def _imp(tmp_path):
    return Imprinter(Ledger(tmp_path / "l.jsonl"))


def test_novel_is_purposeful_but_not_yet_aligned(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=FRAMEWORK, author="anise.damm", title="F", artifact_id="f")
    a = compute_alignment(UNRELATED, imp.ledger)
    assert a.purpose > 0.8           # adds a lot that is not on record
    assert a.truth == 0.0            # but nothing corroborates it -> not yet aligned
    assert a.value == 0.0
    assert "not yet" in a.gloss


def test_duplicate_has_no_purpose(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=FRAMEWORK, author="anise.damm", title="F", artifact_id="f")
    a = compute_alignment(FRAMEWORK, imp.ledger)
    assert a.purpose == 0.0          # already on record, contributes nothing new
    assert a.value == 0.0


def test_derivation_that_coheres_with_two_sources_aligns(tmp_path):
    imp = _imp(tmp_path)
    # two distinct authors hold work the paraphrase coheres with -> corroborated
    imp.imprint(text=FRAMEWORK, author="anise.damm", title="F1", artifact_id="f1")
    imp.imprint(text=FRAMEWORK, author="j.rivera", title="F2", artifact_id="f2")
    a = compute_alignment(PARAPHRASE, imp.ledger)
    assert 0.0 < a.purpose < 1.0     # partly new
    assert a.truth > 0.0             # corroborated by distinct sources
    assert set(a.corroborating_sources) == {"anise.damm", "j.rivera"}
    assert a.value > 0.0


def test_coherence_with_retracted_material_is_not_truth(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=FRAMEWORK, author="anise.damm", title="F", artifact_id="f")
    imp.retract(target_id="f", author="anise.damm", reason="withdrawn")
    a = compute_alignment(FRAMEWORK, imp.ledger)
    assert a.contradicted is True
    assert a.truth == 0.0            # coheres only with withdrawn knowledge


def test_unsound_corpus_yields_no_truth(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=FRAMEWORK, author="a", title="F1", artifact_id="f1")
    imp.imprint(text=FRAMEWORK, author="b", title="F2", artifact_id="f2")
    imp.ledger.records[0].author = "tampered"   # break the chain
    a = compute_alignment(PARAPHRASE, imp.ledger)
    assert a.soundness_ok is False
    assert a.truth == 0.0            # cannot assess fit against a corrupted corpus
