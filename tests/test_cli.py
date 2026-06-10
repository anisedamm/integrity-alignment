"""Tests for the authorship CLI (`python -m integrity_pipeline`)."""

from __future__ import annotations

from integrity_pipeline.cli import main
from integrity_pipeline.signing import generate_signing_key, private_key_hex, public_key_hex


def test_keygen_prints_a_keypair(capsys):
    assert main(["keygen"]) == 0
    out = capsys.readouterr().out
    assert "PRIVATE KEY" in out and "PUBLIC KEY" in out
    lines = [l for l in out.splitlines() if l and not l.startswith("#")]
    assert len(lines[0]) == 64 and len(lines[1]) == 64  # hex private + public


def test_add_then_manifest_prove_and_verify(tmp_path, capsys):
    led = str(tmp_path / "ledger.json")
    proof = str(tmp_path / "proof.json")

    assert main(["--ledger", led, "add", "--id", "f1", "--originator", "anise.damm",
                 "--content", "my research finding", "--created-on", "2026-06-01"]) == 0

    assert main(["--ledger", led, "manifest"]) == 0
    assert "f1" in capsys.readouterr().out

    assert main(["--ledger", led, "prove", "--id", "f1", "--out", proof]) == 0
    capsys.readouterr()
    assert main(["verify", "--bundle", proof]) == 0
    assert "VALID" in capsys.readouterr().out

    assert main(["--ledger", led, "verify-ledger"]) == 0
    assert "INTACT" in capsys.readouterr().out


def test_signed_add_and_author_verification(tmp_path, capsys, monkeypatch):
    key = generate_signing_key()
    monkeypatch.setenv("AUTHOR_KEY", private_key_hex(key))
    led = str(tmp_path / "ledger.json")
    proof = str(tmp_path / "proof.json")

    assert main(["--ledger", led, "add", "--id", "f1", "--originator", "anise.damm",
                 "--content", "signed research", "--created-on", "2026-06-01",
                 "--key-env", "AUTHOR_KEY"]) == 0
    main(["--ledger", led, "prove", "--id", "f1", "--out", proof])
    capsys.readouterr()

    # Verify with the matching public key -> valid incl. author signature.
    assert main(["verify", "--bundle", proof, "--author", f"anise.damm={public_key_hex(key)}"]) == 0
    assert "author signature" in capsys.readouterr().out

    # A wrong public key -> invalid.
    wrong = public_key_hex(generate_signing_key())
    assert main(["verify", "--bundle", proof, "--author", f"anise.damm={wrong}"]) == 1


def test_construction_with_lineage(tmp_path, capsys):
    led = str(tmp_path / "ledger.json")
    main(["--ledger", led, "add", "--id", "c1", "--originator", "anise.damm",
          "--content", "concept", "--created-on", "2026-06-01"])
    assert main(["--ledger", led, "add", "--kind", "construction", "--id", "impl",
                 "--originator", "anise.damm", "--constructor", "claude",
                 "--derived-from", "c1", "--content", "code", "--created-on", "2026-06-02"]) == 0
    main(["--ledger", led, "manifest"])
    out = capsys.readouterr().out
    assert "built by: claude" in out and "derived from: c1" in out
