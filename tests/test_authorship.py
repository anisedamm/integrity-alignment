"""Tests for the Authorship workflow front door + manifest."""

from __future__ import annotations

from integrity_pipeline import Authorship


def seeded() -> Authorship:
    a = Authorship()
    a.register_concept("an original theory", record_id="thy", originator="anise.damm", created_on="2026-06-01")
    a.register_construction(
        "def theory(): ...", record_id="impl", originator="anise.damm",
        constructor="claude", derived_from=["thy"], created_on="2026-06-02",
    )
    return a


def test_register_and_prove_roundtrip():
    a = seeded()
    bundle = a.prove("impl")
    assert Authorship.verify(bundle) == []
    assert a.source_of("impl") == "anise.damm"
    assert bundle["attestation"]["constructor"] == "claude"


def test_ledger_is_tamper_evident():
    a = seeded()
    assert a.verify_ledger() == []


def test_manifest_lists_works_with_one_root():
    a = seeded()
    m = a.manifest(generated_on="2026-06-10")
    assert m["tamper_check"] == []
    assert m["merkle_root"]
    assert [e["record_id"] for e in m["entries"]] == ["thy", "impl"]
    impl = m["entries"][1]
    assert impl["kind"] == "construction"
    assert impl["originator"] == "anise.damm" and impl["constructor"] == "claude"
    assert impl["derived_from"] == ["thy"]
    assert impl["source"] == "anise.damm"


def test_manifest_text_is_human_readable():
    text = seeded().manifest_text(generated_on="2026-06-10")
    assert "AUTHORSHIP MANIFEST" in text
    assert "Merkle root" in text
    assert "INTACT" in text
    assert "source (originator): anise.damm" in text
    assert "built by: claude" in text
    assert "not a claim of ownership" in text  # the honest framing is stated


def test_manifest_flags_tampering(tmp_path):
    import dataclasses

    a = seeded()
    a.ledger._entries[0] = dataclasses.replace(a.ledger._entries[0], originator="someone.else")
    m = a.manifest(generated_on="2026-06-10")
    assert m["tamper_check"] != []
    assert "TAMPERED" in a.manifest_text(generated_on="2026-06-10")


def test_concept_commitment_by_digest_keeps_content_private_then_reveals():
    from integrity_pipeline import raw_digest

    secret = "an unpublished original idea i am not ready to disclose"
    a = Authorship()
    # Commit only the hash - the content is never given to the system.
    a.register_concept(record_id="secret-1", originator="anise.damm",
                       digest=raw_digest(secret), created_on="2026-06-01")

    # The manifest carries the digest and date, never the content.
    m = a.manifest(generated_on="2026-06-10")
    assert m["entries"][0]["content_digest"] == raw_digest(secret)

    # Later, revealing the true content proves it is the committed one.
    assert a.reveal_matches("secret-1", secret) is True
    assert a.reveal_matches("secret-1", "a different idea entirely") is False
    # And it is provable/verifiable like any record.
    assert Authorship.verify(a.prove("secret-1")) == []


def test_register_concept_requires_exactly_one_of_content_or_digest():
    import pytest

    a = Authorship()
    with pytest.raises(ValueError):
        a.register_concept(record_id="x", originator="anise.damm")  # neither
    with pytest.raises(ValueError):
        a.register_concept("c", record_id="x", originator="anise.damm", digest="sha256:ab")  # both
    with pytest.raises(ValueError):
        a.register_concept(record_id="x", originator="anise.damm", digest="not-a-digest")


def test_multi_author_contributions_are_recorded_and_provable():
    a = Authorship()
    a.register_concept("a co-authored framework", record_id="work", originator="anise.damm", created_on="2026-06-01")
    a.register_contribution(
        "anise's core design", record_id="contrib-1", work_id="work",
        contributor="anise.damm", role="author", created_on="2026-06-02",
    )
    a.register_contribution(
        "the implementation", record_id="contrib-2", work_id="work",
        contributor="claude", role="constructor", created_on="2026-06-03",
    )
    a.register_contribution(
        "review and edits", record_id="contrib-3", work_id="work",
        contributor="someone.else", role="editor", created_on="2026-06-04",
    )

    contributors = a.contributors("work")
    assert [(c["contributor"], c["role"]) for c in contributors] == [
        ("anise.damm", "author"),
        ("claude", "constructor"),
        ("someone.else", "editor"),
    ]
    # Each contribution is its own provable, tamper-evident attestation.
    assert a.verify_ledger() == []
    assert Authorship.verify(a.prove("contrib-2")) == []


def test_manifest_renders_contributions():
    a = Authorship()
    a.register_concept("work", record_id="w", originator="anise.damm", created_on="2026-06-01")
    a.register_contribution(
        "part", record_id="c1", work_id="w", contributor="claude", role="constructor",
        created_on="2026-06-02",
    )
    text = a.manifest_text(generated_on="2026-06-10")
    assert "contributor: claude (constructor); to: w" in text


def test_save_load_roundtrip_preserves_proofs(tmp_path):
    a = seeded()
    path = tmp_path / "authorship.json"
    a.save(path)
    b = Authorship.load(path)
    assert b.verify_ledger() == []
    assert Authorship.verify(b.prove("impl")) == []
