"""Tests for P2 - originality observation (describes, never judges, never blocks)."""

from __future__ import annotations

from integrity_pipeline import observe_originality

CORPUS = {
    "src-A": "the quick brown fox jumps over the lazy dog near the old river bank",
    "src-B": "machine learning models require large amounts of training data to perform well",
}


def test_original_text_reads_as_likely_original():
    obs = observe_originality(
        "a completely unrelated note about gardening tomatoes and basil in early spring", CORPUS
    )
    assert obs.max_similarity < 0.3
    assert obs.matched_sources == []
    assert obs.category_hint == "likely original"
    assert not obs.needs_review
    assert obs.originality_estimate > 0.7


def test_verbatim_unacknowledged_copy_is_flagged():
    obs = observe_originality(CORPUS["src-A"], CORPUS)  # exact copy, no quotes
    assert obs.max_similarity == 1.0
    assert obs.matched_sources == ["src-A"]
    assert obs.acknowledged_fraction == 0.0
    assert "unacknowledged" in obs.category_hint
    assert obs.needs_review
    assert obs.overlap_spans  # shows where the overlap is


def test_verbatim_but_quoted_reads_as_reference():
    obs = observe_originality(f'"{CORPUS["src-A"]}"', CORPUS)  # same text, quoted
    assert obs.max_similarity == 1.0
    assert obs.acknowledged_fraction == 1.0
    assert obs.category_hint == "likely reference (acknowledged)"
    assert not obs.needs_review


def test_semantic_hook_surfaces_paraphrase_as_expanded():
    # Low lexical overlap, but an injected semantic scorer reports high similarity
    # -> "expanded from prior work", the paraphrase case lexical alone misses.
    obs = observe_originality(
        "an entirely reworded statement sharing no exact phrases whatsoever here today",
        CORPUS,
        semantic_scorer=lambda a, b: 0.9,
    )
    assert obs.max_similarity < 0.3            # lexical is low
    assert obs.semantic_score == 0.9
    assert "expanded from prior work" in obs.category_hint
    assert obs.needs_review


def test_semantic_off_by_default():
    obs = observe_originality("some text about nothing in particular at all", CORPUS)
    assert obs.semantic_score is None


def test_empty_text_is_insufficient_not_a_verdict():
    obs = observe_originality("", CORPUS)
    assert obs.n_shingles == 0
    assert obs.category_hint == "insufficient text to compare"


def test_observation_carries_no_verdict():
    # P2 must never expose a pass/fail; it only describes.
    obs = observe_originality(CORPUS["src-A"], CORPUS)
    assert not hasattr(obs, "passed")
    assert not hasattr(obs, "verdict")


def test_contraction_apostrophes_do_not_count_as_acknowledgement():
    # Regression: apostrophes in contractions must NOT be read as quotation, or
    # a verbatim unquoted copy is silently cleared as an acknowledged reference.
    doc = "it's the quick brown fox that's jumping over a very lazy dog today"
    obs = observe_originality(doc, {"src": doc})  # verbatim, unquoted, contractions
    assert obs.max_similarity == 1.0
    assert obs.acknowledged_fraction == 0.0
    assert "unacknowledged" in obs.category_hint
    assert obs.needs_review


def test_curly_quoted_copy_reads_as_reference():
    # Smart/curly quotes must be recognised as quotation.
    obs = observe_originality("“" + CORPUS["src-A"] + "”", CORPUS)
    assert obs.acknowledged_fraction == 1.0
    assert obs.category_hint == "likely reference (acknowledged)"


def test_none_text_is_insufficient_not_content():
    # Regression: None must not stringify into a 'none' token treated as content.
    obs = observe_originality(None, CORPUS)
    assert obs.category_hint == "insufficient text to compare"


def test_non_string_corpus_docs_are_skipped():
    obs = observe_originality(CORPUS["src-A"], {"good": CORPUS["src-A"], "bad": None})
    assert obs.matched_sources == ["good"]  # None doc skipped, no crash


def test_corpus_version_is_recorded():
    obs = observe_originality(CORPUS["src-A"], CORPUS, corpus_version="2026-06")
    assert obs.corpus_version == "2026-06"
