"""Tests for the open, drop-in framework: config, init/bookkeep, selfcheck, signal."""

from __future__ import annotations

import json
import subprocess

import pytest

from authorship import (
    Config,
    Imprinter,
    Ledger,
    bookkeep,
    compute_self_fingerprint,
    compute_signal,
    init_environment,
    verify_self,
    write_self_manifest,
)


# --- Config: portable identity --------------------------------------------

def test_config_roundtrip(tmp_path):
    Config(author="someone", default_license="MIT").save(tmp_path)
    loaded = Config.load(tmp_path)
    assert loaded.author == "someone" and loaded.default_license == "MIT"


def test_config_missing_is_explicit(tmp_path):
    with pytest.raises(FileNotFoundError):
        Config.load(tmp_path)


# --- init: drop-in author-stamp -------------------------------------------

def _project(tmp_path):
    (tmp_path / "a.py").write_text("print('hello')\n")
    (tmp_path / "notes.md").write_text("# notes\n")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "c.py").write_text("x = 1\n")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "junk.py").write_text("cached\n")
    return tmp_path


def test_init_stamps_a_dropped_in_environment(tmp_path):
    _project(tmp_path)
    report = init_environment(tmp_path, author="anyone")
    assert set(report.imprinted) == {"a.py", "notes.md", "sub/c.py"}   # not __pycache__
    assert (tmp_path / ".authorship.json").exists()
    assert (tmp_path / "MANIFEST.md").exists()
    led = Ledger(tmp_path / "authorship_ledger.jsonl")
    assert led.verify().ok
    assert all(r.author == "anyone" for r in led.records)


def test_bookkeep_is_idempotent_then_tracks_change(tmp_path):
    _project(tmp_path)
    init_environment(tmp_path, author="anyone")
    assert bookkeep(tmp_path).imprinted == []          # nothing changed
    (tmp_path / "a.py").write_text("print('changed')\n")
    (tmp_path / "new.md").write_text("# new\n")
    again = bookkeep(tmp_path)
    assert set(again.imprinted) == {"a.py", "new.md"}  # changed + new only


# --- selfcheck: the system protects its own code --------------------------

def test_self_fingerprint_covers_the_package():
    fp = compute_self_fingerprint()
    assert "signal.py" in fp and "selfcheck.py" in fp and "ledger.py" in fp


def test_selfcheck_passes_against_a_fresh_baseline(tmp_path):
    baseline = tmp_path / "sm.json"
    write_self_manifest(baseline)
    assert verify_self(baseline).ok


def test_selfcheck_detects_tampering(tmp_path):
    baseline = tmp_path / "sm.json"
    write_self_manifest(baseline)
    data = json.loads(baseline.read_text())
    data["signal.py"] = "0" * 64                       # forge a hash
    data["ghost.py"] = "f" * 64                         # a file that doesn't exist
    baseline.write_text(json.dumps(data))
    result = verify_self(baseline)
    assert not result.ok
    assert "signal.py" in result.changed
    assert "ghost.py" in result.missing


def test_committed_self_manifest_is_current():
    # Guard: the shipped self_manifest.json must match the shipped code, or the
    # framework cannot vouch for itself. Regenerate it if this fails.
    assert verify_self().ok, verify_self().summary


# --- signal = alignment(integrity) x direction(truth) ---------------------

def _git_init(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    return tmp_path


def test_signal_is_one_when_sound_and_pointed_at_truth(tmp_path):
    imp = Imprinter(Ledger(tmp_path / "l.jsonl"))
    imp.imprint(text="a clearly attributed work", author="a", title="w",
                artifact_id="w", source="author")
    sig = compute_signal(imp.ledger, run_self_check=False)
    assert sig.value == 1.0 and sig.integrity and sig.direction


def test_signal_zero_when_integrity_breaks(tmp_path):
    imp = Imprinter(Ledger(tmp_path / "l.jsonl"))
    imp.imprint(text="work", author="a", title="w", artifact_id="w", source="author")
    imp.ledger.records[0].author = "tampered"          # break the chain
    sig = compute_signal(imp.ledger, run_self_check=False)
    assert sig.value == 0.0 and not sig.integrity


def test_signal_zero_when_anchor_points_nowhere(tmp_path):
    _git_init(tmp_path)
    imp = Imprinter(Ledger(tmp_path / "l.jsonl"))
    imp.imprint(text="work", author="a", title="w", artifact_id="w", source="author",
                external_anchor="git:deadbeefdeadbeef")   # unresolvable
    sig = compute_signal(imp.ledger, repo=str(tmp_path), run_self_check=False)
    assert sig.value == 0.0 and sig.integrity and not sig.direction
