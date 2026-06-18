"""Tests for independence-aware corroboration.

Truth solidifies only on distinct INDEPENDENT voices - humans, and human-directed
collaborations keyed by their drafting model. Outputs of the same mirror collapse to
one voice, and a pure mirror reflecting a piece only *expresses* that truth exists (a
floor); it never solidifies it. Two mirrors are not two sources.
"""

from __future__ import annotations

from authorship import (
    Imprinter,
    Ledger,
    alignment_of,
    compute_alignment,
    TRUTH_EXISTS_FLOOR,
)

TEXT = "an original, clearly stated framework idea about integrity and aligned threads"


def _imp(tmp_path):
    return Imprinter(Ledger(tmp_path / "l.jsonl"))


def _p(imp):
    """Imprint the piece under test, owned by human author A."""
    imp.imprint(text=TEXT, author="A", title="P", artifact_id="p", source="author")


def test_pure_mirrors_only_express_and_same_model_collapses(tmp_path):
    imp = _imp(tmp_path); _p(imp)
    imp.imprint(text=TEXT, author="B", title="m1", artifact_id="m1", source="mirror", source_actor="claude")
    imp.imprint(text=TEXT, author="C", title="m2", artifact_id="m2", source="mirror", source_actor="claude")
    a = alignment_of("p", imp.ledger)
    assert a.truth == TRUTH_EXISTS_FLOOR            # truth exists, not solidified
    assert a.corroborating_sources == []           # no independent voice
    assert a.expressed_by == ["claude (mirror)"]   # two outputs of one mirror = one voice
    assert a.truth_band == "expressed"


def test_two_different_mirrors_still_do_not_solidify(tmp_path):
    imp = _imp(tmp_path); _p(imp)
    imp.imprint(text=TEXT, author="B", title="m1", artifact_id="m1", source="mirror", source_actor="claude")
    imp.imprint(text=TEXT, author="C", title="m2", artifact_id="m2", source="mirror", source_actor="gpt")
    a = alignment_of("p", imp.ledger)
    assert a.truth == TRUTH_EXISTS_FLOOR           # no amount of mirror agreement solidifies
    assert a.corroborating_sources == []
    assert set(a.expressed_by) == {"claude (mirror)", "gpt (mirror)"}


def test_mirror_echo_adds_influence_and_expression_only(tmp_path):
    imp = _imp(tmp_path); _p(imp)
    imp.imprint(text="a reflection of it in other words", author="B", title="echo",
                artifact_id="echo", source="mirror", source_actor="claude", parents=["p"])
    a = alignment_of("p", imp.ledger)
    assert a.influence == 1                         # it builds on p
    assert a.truth == TRUTH_EXISTS_FLOOR           # but a mirror only expresses truth
    assert a.corroborating_sources == []
    assert a.expressed_by == ["claude (mirror)"]


def test_one_human_voice_solidifies_partway(tmp_path):
    imp = _imp(tmp_path); _p(imp)
    imp.imprint(text=TEXT, author="B", title="r", artifact_id="r", source="author")
    a = alignment_of("p", imp.ledger)
    assert a.truth == 0.5
    assert a.corroborating_sources == ["B"]
    assert a.truth_band == "solidifying"


def test_two_human_voices_solidify(tmp_path):
    imp = _imp(tmp_path); _p(imp)
    imp.imprint(text=TEXT, author="B", title="r1", artifact_id="r1", source="author")
    imp.imprint(text=TEXT, author="C", title="r2", artifact_id="r2", source="author")
    a = alignment_of("p", imp.ledger)
    assert a.truth == 1.0
    assert a.corroborating_sources == ["B", "C"]
    assert a.truth_band == "solidified"


def test_human_plus_mirror_is_solidifying_not_more(tmp_path):
    imp = _imp(tmp_path); _p(imp)
    imp.imprint(text=TEXT, author="B", title="r", artifact_id="r", source="author")
    imp.imprint(text=TEXT, author="C", title="m", artifact_id="m", source="mirror", source_actor="claude")
    a = alignment_of("p", imp.ledger)
    assert a.truth == 0.5                           # the human solidifies; the mirror only expresses
    assert a.corroborating_sources == ["B"]
    assert a.expressed_by == ["claude (mirror)"]


def test_same_model_collaborations_collapse_to_one_voice(tmp_path):
    imp = _imp(tmp_path); _p(imp)
    imp.imprint(text=TEXT, author="B", title="c1", artifact_id="c1", source="collaboration", source_actor="claude")
    imp.imprint(text=TEXT, author="C", title="c2", artifact_id="c2", source="collaboration", source_actor="claude")
    a = alignment_of("p", imp.ledger)
    assert a.truth == 0.5                           # one drafting model = one voice
    assert a.corroborating_sources == ["claude (collab)"]


def test_different_model_collaborations_are_two_voices(tmp_path):
    imp = _imp(tmp_path); _p(imp)
    imp.imprint(text=TEXT, author="B", title="c1", artifact_id="c1", source="collaboration", source_actor="claude")
    imp.imprint(text=TEXT, author="C", title="c2", artifact_id="c2", source="collaboration", source_actor="gpt")
    a = alignment_of("p", imp.ledger)
    assert a.truth == 1.0
    assert set(a.corroborating_sources) == {"claude (collab)", "gpt (collab)"}


def test_collaboration_without_a_named_model_keys_by_author(tmp_path):
    imp = _imp(tmp_path); _p(imp)
    imp.imprint(text=TEXT, author="B", title="c", artifact_id="c", source="collaboration")  # no actor
    a = alignment_of("p", imp.ledger)
    assert a.corroborating_sources == ["B"]        # nothing to collapse -> a human-directed voice
    assert a.truth == 0.5


def test_contradiction_collapses_truth_even_with_a_mirror(tmp_path):
    imp = _imp(tmp_path); _p(imp)
    imp.imprint(text="a different claim entirely about unrelated matters", author="D",
                title="q", artifact_id="q", source="author")
    imp.imprint(text=TEXT, author="B", title="m", artifact_id="m", source="mirror", source_actor="claude")
    imp.dispute(a_id="p", b_id="q", author="E", reason="they conflict")
    a = alignment_of("p", imp.ledger)
    assert a.contradicted is True
    assert a.truth == 0.0                           # the floor does not rescue a contested piece
    assert a.truth_band == "none"


def test_compute_alignment_two_mirror_records_do_not_solidify(tmp_path):
    # the read path (incoming text) honours the same independence rule
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="B", title="m1", artifact_id="m1", source="mirror", source_actor="claude")
    imp.imprint(text=TEXT, author="C", title="m2", artifact_id="m2", source="mirror", source_actor="claude")
    a = compute_alignment(TEXT, imp.ledger)
    assert a.truth == TRUTH_EXISTS_FLOOR
    assert a.corroborating_sources == []
    assert a.expressed_by == ["claude (mirror)"]
