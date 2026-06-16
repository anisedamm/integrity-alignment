"""Tests for the two parallel streams (human vs mirror) and the intent/noise gauge."""

from __future__ import annotations

from authorship import Imprinter, Ledger, gauge_input, stream_view
from authorship.provenance import SOURCE_COLLABORATION, SOURCE_MIRROR

IDEA = "an original framework idea about proxies, integrity, and aligned threads"


def _imp(tmp_path):
    return Imprinter(Ledger(tmp_path / "l.jsonl"))


# --- two parallel streams --------------------------------------------------

def test_streams_partition_by_source(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=IDEA, author="anise", title="H", artifact_id="h", source="author")
    imp.imprint(text="a mirror reflection grounded in h", author="anise", title="M",
                artifact_id="m", source=SOURCE_MIRROR, source_actor="claude", parents=["h"])
    view = stream_view(imp.ledger)
    assert view.human == ["h"] and view.mirror == ["m"]


def test_grounded_mirror_keeps_streams_parallel(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=IDEA, author="anise", title="H", artifact_id="h", source="author")
    imp.imprint(text="reflection", author="anise", title="M", artifact_id="m",
                source=SOURCE_MIRROR, source_actor="claude", parents=["h"])
    view = stream_view(imp.ledger)
    assert view.grounded == ["m"] and view.untethered == []
    assert view.parallelism == 1.0          # the mirror reflects the human


def test_untethered_mirror_thought_lowers_parallelism(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=IDEA, author="anise", title="H", artifact_id="h", source="author")
    # a mirror record with no human ancestor: the streams diverge
    imp.imprint(text="model thought on its own", author="anise", title="M",
                artifact_id="m", source=SOURCE_MIRROR, source_actor="claude", parents=[])
    view = stream_view(imp.ledger)
    assert view.untethered == ["m"]
    assert view.parallelism == 0.0


def test_no_mirror_stream_is_fully_parallel(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=IDEA, author="anise", title="H", artifact_id="h", source="author")
    assert stream_view(imp.ledger).parallelism == 1.0   # nothing has drifted


# --- intent / purpose gauge + noise threshold ------------------------------

def test_novel_input_is_signal(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=IDEA, author="anise", title="H", artifact_id="h")
    g = gauge_input("a completely different and new line of reasoning entirely", imp.ledger)
    assert g.is_signal and g.purpose > 0.2          # it adds something new


def test_redundant_uncorroborated_restatement_is_noise(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=IDEA, author="anise", title="H", artifact_id="h")
    # the same text again, from the same single author -> no new purpose, no
    # independent corroboration -> noise for truth
    g = gauge_input(IDEA, imp.ledger)
    assert not g.is_signal and g.classification == "NOISE"


def test_corroborated_duplicate_is_signal(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=IDEA, author="anise", title="H", artifact_id="h")
    imp.imprint(text=IDEA, author="other", title="H2", artifact_id="h2")  # distinct author
    g = gauge_input(IDEA, imp.ledger)
    assert g.is_signal                              # it reinforces (coheres), even if not new
    assert g.coherence >= 0.2
