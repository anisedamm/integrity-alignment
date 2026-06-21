"""Anchors: turn an external timestamp reference into a *checkable* proof.

A record's `external_anchor` ties it to a witness whose clock you do not control.
Until now it was just a string; this module verifies it.

The one anchor verifiable in any git checkout is a **git commit**: a record that
references commit C was created no earlier than C, so C's commit date is a
provable lower bound on the record's age, and - once the ledger is pushed - the
commit that *contains* a record is an upper bound (it existed by then). Both come
from GitHub's clock, not yours, which is what makes the priority claim real.

The interface is pluggable on the anchor's scheme (`git:` / `ots:` / `tsa:` /
URL). Schemes that need a network service (OpenTimestamps, an RFC-3161 TSA) are
reported as *unverified-here* rather than faked - an honest "not checked" beats a
false green, the same rule the rest of the system runs on.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass

from .ledger import Ledger

_SHA_RE = re.compile(r"^[0-9a-fA-F]{7,64}$")


@dataclass
class AnchorStatus:
    anchor: str
    scheme: str
    resolved: bool | None       # True verified, False broken, None not checkable here
    timestamp: str | None       # witnessed time, when the scheme yields one
    detail: str


def parse_anchor(anchor: str) -> tuple[str, str]:
    """Split 'scheme:ref' into a lowercased scheme and its reference."""
    if anchor.startswith(("http://", "https://")):
        return "url", anchor
    if ":" in anchor:
        scheme, ref = anchor.split(":", 1)
        return scheme.lower(), ref
    return "unknown", anchor


def _git(args: list[str], repo: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", repo, *args], capture_output=True, text=True
    )


def verify_anchor(anchor: str, repo: str = ".") -> AnchorStatus:
    """Verify a single anchor against its witness (git today; others reported honestly)."""
    scheme, ref = parse_anchor(anchor)
    if scheme == "git":
        if not _SHA_RE.match(ref):
            return AnchorStatus(anchor, scheme, False, None, "malformed git ref")
        exists = _git(["cat-file", "-e", f"{ref}^{{commit}}"], repo)
        if exists.returncode != 0:
            return AnchorStatus(anchor, scheme, False, None, "commit not found in repo")
        shown = _git(["show", "-s", "--format=%cI", ref], repo)
        ts = shown.stdout.strip() or None
        return AnchorStatus(
            anchor, scheme, True, ts, "commit resolves; its date is a lower-bound witness"
        )
    if scheme == "ots":
        try:
            import opentimestamps  # noqa: F401
            detail = "ots: proof present; verify with the opentimestamps client (`ots verify`)"
        except ImportError:
            detail = "ots: install 'opentimestamps' to verify the Bitcoin attestation"
        return AnchorStatus(anchor, scheme, None, ref, detail)
    if scheme == "session":
        # the cloud stream's account-attestation: verified to its issuer if signed,
        # honestly reported unverified if not - never the custody a key gives.
        from pathlib import Path

        from .sessions import SessionAttestation, verify_attestation

        path = Path(ref)
        if not path.is_absolute() and not path.exists():
            path = Path(repo) / ref
        try:
            att = SessionAttestation.read(path)
        except (FileNotFoundError, OSError):
            return AnchorStatus(anchor, scheme, False, None, "session attestation file not found")
        except (ValueError, TypeError):
            return AnchorStatus(anchor, scheme, False, None, "malformed session attestation")
        v = verify_attestation(att)
        return AnchorStatus(anchor, scheme, v.resolved, v.timestamp, v.detail)
    return AnchorStatus(
        anchor, scheme, None, None,
        f"{scheme}: external witness not verifiable in this environment",
    )


def verify_ledger_anchors(ledger: Ledger, repo: str = ".") -> list[tuple[str, AnchorStatus]]:
    """Verify every record's anchor; returns (record_id, status) pairs."""
    return [
        (r.id, verify_anchor(r.external_anchor, repo))
        for r in ledger.records
        if r.external_anchor
    ]


def git_head(repo: str = ".") -> str | None:
    """The current commit SHA, as a ready-to-use 'git:<sha>' anchor reference."""
    r = _git(["rev-parse", "HEAD"], repo)
    return r.stdout.strip() if r.returncode == 0 else None
