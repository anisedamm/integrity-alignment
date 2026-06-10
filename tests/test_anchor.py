"""Tests for automatic anchoring (git commit + OpenTimestamps, best-effort)."""

from __future__ import annotations

import subprocess

import pytest

from integrity_pipeline import Authorship, anchor_file, tool_available
from integrity_pipeline.anchor import git_commit, opentimestamps_stamp


def _init_repo(path):
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=path, check=True)


def test_tool_available():
    assert tool_available("git") is True
    assert tool_available("definitely-not-a-real-binary-xyz") is False


def test_git_commit_into_a_real_repo(tmp_path):
    _init_repo(tmp_path)
    f = tmp_path / "manifest.json"
    f.write_text("{}")
    result = git_commit(f, message="anchor test", repo_dir=str(tmp_path))
    assert result.ok and "commit" in result.detail


def test_git_commit_skips_when_not_a_repo(tmp_path):
    f = tmp_path / "x.txt"
    f.write_text("hi")
    result = git_commit(f, repo_dir=str(tmp_path), message="m")
    assert not result.ok and "not a git repository" in result.detail


def test_opentimestamps_skips_gracefully_when_absent(tmp_path, monkeypatch):
    # Deterministic: force `ots` absent (don't depend on ambient install state).
    import integrity_pipeline.anchor as anchor_mod
    monkeypatch.setattr(anchor_mod.shutil, "which", lambda name: None)
    f = tmp_path / "m.json"
    f.write_text("{}")
    result = opentimestamps_stamp(f)
    assert not result.ok and "not installed" in result.detail


def test_anchor_file_reports_each_step(tmp_path, monkeypatch):
    import integrity_pipeline.anchor as anchor_mod
    # git present, ots absent - deterministic regardless of the environment.
    monkeypatch.setattr(anchor_mod.shutil, "which", lambda name: "/usr/bin/git" if name == "git" else None)
    _init_repo(tmp_path)
    f = tmp_path / "manifest.json"
    f.write_text("{}")
    report = anchor_file(f, message="m", repo_dir=str(tmp_path))
    steps = {s.step: s.ok for s in report.steps}
    assert steps["git-commit"] is True          # git ran
    assert steps["opentimestamps"] is False      # ots forced-absent -> skipped, honestly
    assert "opentimestamps: skipped" in report.headline


def test_authorship_anchor_writes_and_commits_manifest(tmp_path):
    _init_repo(tmp_path)
    a = Authorship()
    a.register_concept("an idea", record_id="thy", originator="anise.damm", created_on="2026-06-01")
    path = tmp_path / "authorship_manifest.json"
    report = a.anchor(path, repo_dir=str(tmp_path))
    assert path.exists()  # manifest written
    assert any(s.step == "git-commit" and s.ok for s in report.steps)
