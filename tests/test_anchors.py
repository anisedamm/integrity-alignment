"""Tests for verifiable external anchors (git commits today)."""

from __future__ import annotations

import subprocess

import pytest

from authorship import (
    Imprinter,
    Ledger,
    git_head,
    parse_anchor,
    verify_anchor,
    verify_ledger_anchors,
)


def _git(args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


@pytest.fixture
def git_repo(tmp_path):
    _git(["init", "-q"], tmp_path)
    _git(["config", "user.email", "t@example.com"], tmp_path)
    _git(["config", "user.name", "t"], tmp_path)
    (tmp_path / "f.txt").write_text("hello")
    _git(["add", "."], tmp_path)
    # --no-gpg-sign: some environments force commit signing globally, which would
    # fail in a throwaway repo and has nothing to do with what we are testing.
    _git(["commit", "--no-gpg-sign", "-q", "-m", "first"], tmp_path)
    return tmp_path


def test_parse_anchor():
    assert parse_anchor("git:abc123") == ("git", "abc123")
    assert parse_anchor("https://x/y")[0] == "url"
    assert parse_anchor("bare")[0] == "unknown"


def test_git_anchor_resolves_with_timestamp(git_repo):
    sha = git_head(str(git_repo))
    assert sha
    status = verify_anchor(f"git:{sha}", repo=str(git_repo))
    assert status.resolved is True
    assert status.timestamp and "T" in status.timestamp   # ISO-8601 witnessed time


def test_unknown_commit_is_unresolved(git_repo):
    status = verify_anchor("git:deadbeefdeadbeef", repo=str(git_repo))
    assert status.resolved is False


def test_malformed_git_ref_is_rejected(git_repo):
    # An anchor that is not a hex sha must never reach git as an option/flag.
    status = verify_anchor("git:--help", repo=str(git_repo))
    assert status.resolved is False and "malformed" in status.detail


def test_non_git_scheme_is_reported_not_faked(git_repo):
    status = verify_anchor("ots:pending-proof", repo=str(git_repo))
    assert status.resolved is None              # honest "not checkable here", not a pass


def test_verify_ledger_anchors_over_records(git_repo, tmp_path):
    sha = git_head(str(git_repo))
    imp = Imprinter(Ledger(tmp_path / "ledger.jsonl"))
    imp.imprint(text="a work", author="a", title="W", artifact_id="w",
                external_anchor=f"git:{sha}")
    imp.imprint(text="no anchor here", author="a", title="X", artifact_id="x")
    results = verify_ledger_anchors(imp.ledger, repo=str(git_repo))
    assert len(results) == 1 and results[0][0] == "w"   # only the anchored record
    assert results[0][1].resolved is True
