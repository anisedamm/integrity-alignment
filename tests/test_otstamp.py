"""Tests for the OpenTimestamps hook: graceful offline + the ots: anchor branch.

No live network: we point at an unreachable calendar to prove the hook degrades
honestly (records the failure, fakes nothing, never crashes).
"""

from __future__ import annotations

import hashlib
import json

import pytest

from authorship import stamp_digest, write_proof
from authorship.anchors import verify_anchor

DIGEST = hashlib.sha256(b"the chain head").hexdigest()
UNREACHABLE = ["http://127.0.0.1:1"]   # nothing listens here


def test_rejects_non_sha256_digest():
    with pytest.raises(ValueError):
        stamp_digest("abcd")           # not 32 bytes


def test_offline_degrades_without_crashing():
    result = stamp_digest(DIGEST, calendars=UNREACHABLE, timeout=1.0)
    assert not result.ok                # no proof
    assert result.errors                # the failure is recorded
    assert "dormant" in result.summary  # honest about being inactive
    assert result.proofs == {}          # nothing faked


def test_write_proof_persists_the_attempt(tmp_path):
    result = stamp_digest(DIGEST, calendars=UNREACHABLE, timeout=1.0)
    result.proofs["fake-cal"] = "BASE64=="     # simulate one success for the writer
    path = write_proof(result, tmp_path / "MANIFEST.ots")
    data = json.loads(path.read_text())
    assert data["digest"] == DIGEST and "fake-cal" in data["calendars"]


def test_ots_anchor_is_reported_not_faked():
    status = verify_anchor("ots:MANIFEST.ots")
    assert status.scheme == "ots"
    assert status.resolved is None      # never a false "verified"
    assert "ots" in status.detail.lower()
