"""Tests for information type and the transcription journey of an element."""

from __future__ import annotations

from authorship import (
    Imprinter,
    Ledger,
    check_journey,
    detect_info_type,
    fingerprint_bytes,
    journey,
    journey_summary,
)
from authorship.fingerprint import fingerprint

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32     # PNG magic + junk (a "photo")


def _imp(tmp_path):
    return Imprinter(Ledger(tmp_path / "l.jsonl"))


# --- information type detection -------------------------------------------

def test_detects_code_image_data_text():
    assert detect_info_type("main.py", b"print(1)") == "code"
    assert detect_info_type("photo.jpg", b"") == "image"
    assert detect_info_type("rows.csv", b"a,b") == "data"
    assert detect_info_type("notes.md", b"# hi") == "text"


def test_magic_bytes_beat_a_missing_extension():
    assert detect_info_type("noext", PNG) == "image"


def test_binary_sniff_falls_back():
    assert detect_info_type("mystery", b"\x00\x01\x02\x03") == "binary"


def test_binary_fingerprint_hashes_without_a_signature():
    fp = fingerprint_bytes(PNG)
    assert fp.content_hash and fp.n_shingles == 0
    # a photo never falsely "matches" text
    from authorship import jaccard
    assert jaccard(fp.signature, fingerprint("some words here").signature) == 0.0


def test_imprint_records_info_type(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text="print('x')", author="a", title="m.py", artifact_id="m",
                info_type="code")
    assert imp.ledger.records[0].info_type == "code"


# --- transcription journey -------------------------------------------------

def test_an_element_is_snapshotted_across_stages(tmp_path):
    imp = _imp(tmp_path)
    # a photo enters, is read into a description, becomes code
    imp.transcribe(element="img1", stage="entry", author="a", data=PNG, name="p.png")
    imp.transcribe(element="img1", stage="read", author="a", text="a red square")
    imp.transcribe(element="img1", stage="code", author="a", text="draw_square('red')",
                   name="x.py")
    steps = journey(imp.ledger, "img1")
    assert [s.stage for s in steps] == ["entry", "read", "code"]
    assert [s.info_type for s in steps] == ["image", "text", "code"]
    assert imp.ledger.verify().ok


def test_stages_are_chained_in_order(tmp_path):
    imp = _imp(tmp_path)
    imp.transcribe(element="e", stage="entry", author="a", text="raw")
    imp.transcribe(element="e", stage="output", author="a", text="done")
    recs = [r for r in imp.ledger.records if r.element == "e"]
    assert recs[1].parents == [recs[0].id]      # each stage builds on the previous
    assert "entry(text) -> output(text)" in journey_summary(imp.ledger, "e")


def test_journeys_do_not_cross_elements(tmp_path):
    imp = _imp(tmp_path)
    imp.transcribe(element="a", stage="entry", author="x", text="one")
    imp.transcribe(element="b", stage="entry", author="x", text="two")
    assert len(journey(imp.ledger, "a")) == 1
    assert len(journey(imp.ledger, "b")) == 1


# --- pipeline check --------------------------------------------------------

def test_clean_pipeline_passes_the_check(tmp_path):
    imp = _imp(tmp_path)
    for stage in ("entry", "input", "read", "output", "code"):
        imp.transcribe(element="e", stage=stage, author="x", text=stage)
    c = check_journey(imp.ledger, "e")
    assert c.ok and c.in_order and not c.skipped and not c.unknown


def test_skipped_stages_are_flagged(tmp_path):
    imp = _imp(tmp_path)
    imp.transcribe(element="e", stage="entry", author="x", text="raw")
    imp.transcribe(element="e", stage="code", author="x", text="done")  # skips input/read/output
    c = check_journey(imp.ledger, "e")
    assert c.skipped == ["input", "read", "output"]
    assert not c.ok and c.in_order        # in order, but incomplete


def test_backwards_steps_are_flagged(tmp_path):
    imp = _imp(tmp_path)
    imp.transcribe(element="e", stage="read", author="x", text="r")
    imp.transcribe(element="e", stage="entry", author="x", text="e")   # went backwards
    c = check_journey(imp.ledger, "e")
    assert not c.in_order and "entry" in c.out_of_order


def test_off_pipeline_stages_are_reported(tmp_path):
    imp = _imp(tmp_path)
    imp.transcribe(element="e", stage="entry", author="x", text="raw")
    imp.transcribe(element="e", stage="review", author="x", text="checked")  # not in pipeline
    c = check_journey(imp.ledger, "e")
    assert c.unknown == ["review"]


def test_a_project_can_declare_its_own_pipeline(tmp_path):
    imp = _imp(tmp_path)
    imp.transcribe(element="e", stage="draft", author="x", text="d")
    imp.transcribe(element="e", stage="final", author="x", text="f")
    # default pipeline would call these off-pipeline; a custom one accepts them
    assert check_journey(imp.ledger, "e").unknown == ["draft", "final"]
    custom = check_journey(imp.ledger, "e", ["draft", "review", "final"])
    assert custom.unknown == [] and custom.skipped == ["review"]


def test_elements_lists_journeys(tmp_path):
    imp = _imp(tmp_path)
    imp.transcribe(element="a", stage="entry", author="x", text="1")
    imp.transcribe(element="b", stage="entry", author="x", text="2")
    imp.imprint(text="not a transcript", author="x", title="W", artifact_id="w")
    from authorship import elements as list_elements
    assert list_elements(imp.ledger) == ["a", "b"]
