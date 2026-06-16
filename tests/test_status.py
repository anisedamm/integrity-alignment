"""Tests for the one-screen status dashboard and disputes in the manifest."""

from __future__ import annotations

from authorship import Imprinter, Ledger, build_manifest
from authorship.__main__ import main

TEXT = "a clearly attributed foundational idea about integrity and aligned threads"


def _imp(tmp_path):
    return Imprinter(Ledger(tmp_path / "l.jsonl"))


def test_status_runs_and_reports_ok(tmp_path, capsys):
    led = tmp_path / "l.jsonl"
    imp = Imprinter(Ledger(led))
    imp.imprint(text=TEXT, author="x", title="A", artifact_id="a", source="author")
    rc = main(["--ledger", str(led), "status", "--frame", str(tmp_path / "none.json")])
    out = capsys.readouterr().out
    assert rc == 0
    assert "signal" in out and "coherence" in out and "chain" in out


def test_status_nonzero_when_signal_zero(tmp_path, capsys):
    led = tmp_path / "l.jsonl"
    imp = Imprinter(Ledger(led))
    imp.imprint(text=TEXT, author="x", title="A", artifact_id="a", source="author")
    imp.ledger.records[0].author = "tampered"
    # persist the tamper so the CLI (which reloads) sees a broken chain
    import json
    from dataclasses import asdict
    led.write_text(json.dumps(asdict(imp.ledger.records[0]), separators=(",", ":")) + "\n")
    rc = main(["--ledger", str(led), "status", "--frame", str(tmp_path / "none.json")])
    assert rc == 1
    assert "NOT trustworthy" in capsys.readouterr().out


def test_manifest_standing_shows_disputes(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="x", title="P", artifact_id="p")
    imp.imprint(text=TEXT + " variant", author="y", title="Q", artifact_id="q")
    imp.dispute(a_id="p", b_id="q", author="z", reason="conflict")
    m = build_manifest(imp.ledger, generated_at="t")
    assert "disputed (forked)" in m
    assert "'p'" in m and "'q'" in m
