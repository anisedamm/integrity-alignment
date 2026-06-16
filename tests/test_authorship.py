"""Tests for the authorship framework: recognition + the timestamped ledger."""

from __future__ import annotations

from authorship import (
    Ledger,
    Recogniser,
    RECOGNITION_THRESHOLD,
    fingerprint,
    jaccard,
    normalize,
    shingles,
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


# --- Fingerprinting -------------------------------------------------------

def test_normalize_strips_case_and_punctuation():
    assert normalize("Hello, WORLD!!  ") == "hello world"


def test_shingles_fall_back_to_unigrams_when_short():
    assert shingles("just three words", k=5) == frozenset({"just", "three", "words"})


def test_identical_text_has_identical_fingerprint():
    assert fingerprint(FRAMEWORK).content_hash == fingerprint(FRAMEWORK).content_hash


def test_self_similarity_is_one():
    fp = fingerprint(FRAMEWORK)
    assert jaccard(fp.signature, fp.signature) == 1.0


def test_paraphrase_is_similar_unrelated_is_not():
    base = fingerprint(FRAMEWORK).signature
    near = jaccard(base, fingerprint(PARAPHRASE).signature)
    far = jaccard(base, fingerprint(UNRELATED).signature)
    assert near > RECOGNITION_THRESHOLD   # survives rewording, clears the line
    assert far < 0.05                     # does not collide with unrelated prose
    assert near > far


def test_empty_text_never_matches():
    assert jaccard(fingerprint("").signature, fingerprint(FRAMEWORK).signature) == 0.0


# --- Ledger: documenting authorship with timestamps -----------------------

def _ledger(tmp_path):
    return Ledger(tmp_path / "ledger.jsonl")


def test_register_records_author_and_timestamp(tmp_path):
    led = _ledger(tmp_path)
    rec = led.register(
        artifact_id="framework",
        author="anise.damm",
        title="Three-layer framework",
        text=FRAMEWORK,
        recorded_at="2026-06-16T00:00:00+00:00",
    )
    assert rec.author == "anise.damm"
    assert rec.recorded_at == "2026-06-16T00:00:00+00:00"
    assert rec.entry_hash and rec.prev_hash == "0" * 64


def test_ledger_persists_and_reloads(tmp_path):
    path = tmp_path / "ledger.jsonl"
    Ledger(path).register(artifact_id="f", author="a", title="t", text=FRAMEWORK)
    reloaded = Ledger(path)
    assert len(reloaded.records) == 1
    assert reloaded.records[0].author == "a"


def test_chain_links_each_record_to_the_previous(tmp_path):
    led = _ledger(tmp_path)
    r1 = led.register(artifact_id="a", author="x", title="A", text=FRAMEWORK)
    r2 = led.register(artifact_id="b", author="x", title="B", text=PARAPHRASE)
    assert r2.prev_hash == r1.entry_hash
    assert led.verify().ok


def test_verify_detects_tampering(tmp_path):
    led = _ledger(tmp_path)
    led.register(artifact_id="a", author="x", title="A", text=FRAMEWORK)
    led.register(artifact_id="b", author="x", title="B", text=PARAPHRASE)
    # Forge a past record's author without recomputing the chain.
    led.records[0].author = "impostor"
    v = led.verify()
    assert not v.ok
    assert v.broken_at == 0
    assert "altered" in v.reason


# --- Recognition: sourcing a framework to an individual -------------------

def _seeded(tmp_path):
    led = _ledger(tmp_path)
    led.register(
        artifact_id="framework",
        author="anise.damm",
        title="Three-layer framework",
        text=FRAMEWORK,
        created_claimed="2026-05-01",
    )
    return Recogniser(led)


def test_recognise_verbatim_is_proof(tmp_path):
    result = _seeded(tmp_path).recognise(FRAMEWORK)
    assert result.tier == "VERBATIM"
    assert result.best.author == "anise.damm"
    assert "proof" in result.verdict


def test_recognise_paraphrase_is_a_proxy(tmp_path):
    result = _seeded(tmp_path).recognise(PARAPHRASE)
    assert result.tier == "RECOGNISED"
    assert result.best.author == "anise.damm"
    assert "proxy" in result.verdict          # never overstated as proof


def test_unrelated_text_is_not_attributed(tmp_path):
    result = _seeded(tmp_path).recognise(UNRELATED)
    assert result.tier == "UNRECOGNISED"


def test_empty_ledger_recognises_nothing(tmp_path):
    result = Recogniser(_ledger(tmp_path)).recognise(FRAMEWORK)
    assert result.tier == "UNRECOGNISED"
    assert result.best is None
