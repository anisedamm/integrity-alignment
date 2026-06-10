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


def test_save_load_roundtrip_preserves_proofs(tmp_path):
    a = seeded()
    path = tmp_path / "authorship.json"
    a.save(path)
    b = Authorship.load(path)
    assert b.verify_ledger() == []
    assert Authorship.verify(b.prove("impl")) == []
