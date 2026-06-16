"""Tests for the active recorder: provenance, novelty, imprint, manifest."""

from __future__ import annotations

import pytest

from authorship import (
    Imprinter,
    Ledger,
    assess_novelty,
    build_manifest,
    integrity_warnings,
    is_original,
    write_manifest,
)
from authorship.provenance import (
    SOURCE_AUTHOR,
    SOURCE_EXTERNAL,
    SOURCE_MIRROR,
)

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
    "Trust a gate only so far as you keep watching the gap to the goal it "
    "stands for."
)

UNRELATED = (
    "The harbour fog rolled in past midnight while the lighthouse keeper "
    "brewed coffee and counted the gulls wheeling over the empty pier."
)


def _imprinter(tmp_path) -> Imprinter:
    return Imprinter(Ledger(tmp_path / "ledger.jsonl"))


def _seed(imprinter: Imprinter) -> None:
    imprinter.imprint(
        text=FRAMEWORK,
        author="anise.damm",
        title="Framework",
        artifact_id="framework",
        kind="framework",
        source=SOURCE_AUTHOR,
    )


# --- Provenance: author vs mirror -----------------------------------------

def test_only_author_is_an_original_source():
    assert is_original(SOURCE_AUTHOR)
    assert not is_original(SOURCE_MIRROR)


def test_unknown_source_is_rejected():
    with pytest.raises(ValueError):
        integrity_warnings("ghostwriter", source_actor=None, parents=[])


def test_mirror_without_lineage_warns():
    warns = integrity_warnings(SOURCE_MIRROR, source_actor="claude", parents=[])
    assert any("lineage" in w for w in warns)


def test_mirror_with_lineage_and_actor_is_clean():
    warns = integrity_warnings(SOURCE_MIRROR, source_actor="claude", parents=["framework"])
    assert warns == []


def test_external_without_attribution_warns():
    warns = integrity_warnings(SOURCE_EXTERNAL, source_actor=None, parents=["x"])
    assert any("unattributed" in w for w in warns)


# --- Novelty: is it new? --------------------------------------------------

def test_empty_corpus_is_novel(tmp_path):
    n = assess_novelty(FRAMEWORK, _imprinter(tmp_path).ledger)
    assert n.verdict == "NOVEL"


def test_exact_reimprint_is_duplicate(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp)
    n = assess_novelty(FRAMEWORK, imp.ledger)
    assert n.verdict == "DUPLICATE"
    assert not n.is_new


def test_paraphrase_is_a_derivation(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp)
    n = assess_novelty(PARAPHRASE, imp.ledger)
    assert n.verdict == "DERIVATION"
    assert n.is_new            # it builds on prior work but adds material


def test_unrelated_is_novel(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp)
    n = assess_novelty(UNRELATED, imp.ledger)
    assert n.verdict == "NOVEL"
    assert n.is_new


# --- Imprint: the active recorder -----------------------------------------

def test_imprint_returns_receipt_and_grows_chain(tmp_path):
    imp = _imprinter(tmp_path)
    receipt = imp.imprint(
        text=FRAMEWORK, author="anise.damm", title="Framework",
        artifact_id="framework",
    )
    assert receipt.record.author == "anise.damm"
    assert receipt.novelty.verdict == "NOVEL"   # first thing in an empty ledger
    assert imp.ledger.verify().ok


def test_imprint_flags_a_mirror_without_lineage(tmp_path):
    imp = _imprinter(tmp_path)
    receipt = imp.imprint(
        text=PARAPHRASE, author="anise.damm", title="Reflection",
        artifact_id="reflection", source=SOURCE_MIRROR, source_actor="claude",
    )
    assert any("lineage" in w for w in receipt.warnings)


# --- Attribute: where from / who / is it new ------------------------------

def test_attribute_answers_all_three_for_owned_work(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp)
    ans = imp.attribute(FRAMEWORK)
    assert ans.recognition.tier == "VERBATIM"
    assert ans.owner == "anise.damm"
    assert ans.source == SOURCE_AUTHOR
    assert ans.novelty.verdict == "DUPLICATE"


def test_attribute_distinguishes_a_mirror_from_its_author(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp)
    # A model-produced reflection of the author's framework, recorded honestly.
    imp.imprint(
        text=PARAPHRASE, author="anise.damm", title="Reflection",
        artifact_id="reflection", source=SOURCE_MIRROR, source_actor="claude",
        parents=["framework"],
    )
    ans = imp.attribute(PARAPHRASE)
    assert ans.source == SOURCE_MIRROR        # produced by a mirror,
    assert ans.owner == "anise.damm"          # but still owned by the author,
    assert ans.lineage == ["framework"]       # reflecting this author-information


def test_derive_builds_on_cleared_parents(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp)                                  # imprints id "framework"
    receipt = imp.derive(
        text=PARAPHRASE + " and a genuinely new extension of the idea",
        author="anise.damm", title="Extension", artifact_id="extension",
        parents=["framework"],
    )
    assert receipt.record.parents == ["framework"]
    assert receipt.record.kind == "derivation"
    assert imp.ledger.verify().ok


def test_derive_requires_parents(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp)
    with pytest.raises(ValueError):
        imp.derive(text="x", author="a", title="t", artifact_id="t", parents=[])


def test_derive_refuses_uncleared_parents(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp)
    with pytest.raises(ValueError):
        imp.derive(text="x", author="a", title="t", artifact_id="t",
                   parents=["does-not-exist"])


def test_attribute_unrecognised_text_has_no_source(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp)
    ans = imp.attribute(UNRELATED)
    assert ans.recognition.tier == "UNRECOGNISED"
    assert ans.source is None
    assert ans.novelty.verdict == "NOVEL"


# --- Manifest: real-world, publishable proof ------------------------------

def test_manifest_carries_the_head_hash_and_is_stable(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp)
    m1 = build_manifest(imp.ledger, generated_at="t")
    m2 = build_manifest(imp.ledger, generated_at="t")
    assert imp.ledger.head_hash in m1
    assert m1 == m2                            # deterministic given the chain
    assert "defensive publication" in m1.lower()


def test_manifest_reports_a_broken_chain(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp)
    imp.ledger.records[0].author = "impostor"  # tamper after recording
    assert "BROKEN" in build_manifest(imp.ledger)


def test_write_manifest_creates_file(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp)
    out = tmp_path / "MANIFEST.md"
    write_manifest(imp.ledger, out)
    assert out.exists() and imp.ledger.head_hash in out.read_text()
