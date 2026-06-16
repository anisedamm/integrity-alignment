"""Self-check: the framework protects its own integrity.

A system that vouches for other things must be able to vouch for itself. This
records a fingerprint of every source file in the `authorship` package and
verifies the running code still matches it - so tampering with the auditor is
detectable, not silent.

Honest about the regress (the same humility the rest of the system runs on): a
recorded self-fingerprint is **tamper-evident, not tamper-proof**. An attacker
who controls the repo can edit the code *and* regenerate the manifest - but only
as a visible commit, against the git history and (once published) the manifest's
anchored hash. The regress bottoms out where it always does: in a human reading a
diff, in the open. Strengthen it by signing `self_manifest.json` with a
maintainer key; the verifier already reports exactly what changed.

Pure standard library.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

_PKG = Path(__file__).resolve().parent
SELF_MANIFEST = _PKG / "self_manifest.json"


def _source_files() -> list[Path]:
    """Every .py file in the package - the code whose integrity we vouch for."""
    return sorted(p for p in _PKG.glob("*.py"))


def compute_self_fingerprint() -> dict[str, str]:
    """Map each package source file to the sha256 of its bytes."""
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in _source_files()
    }


def write_self_manifest(path: Path = SELF_MANIFEST) -> Path:
    """Record the current code's fingerprint as the known-good baseline."""
    path.write_text(
        json.dumps(compute_self_fingerprint(), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return path


@dataclass
class SelfCheckResult:
    ok: bool
    changed: list[str] = field(default_factory=list)   # file differs from baseline
    missing: list[str] = field(default_factory=list)   # baseline file now absent
    added: list[str] = field(default_factory=list)     # file not in the baseline

    @property
    def summary(self) -> str:
        if self.ok:
            return "self-check OK: framework code matches its recorded fingerprint"
        bits = []
        if self.changed:
            bits.append(f"changed={self.changed}")
        if self.missing:
            bits.append(f"missing={self.missing}")
        if self.added:
            bits.append(f"added={self.added}")
        return "self-check FAILED: framework code altered - " + ", ".join(bits)


def verify_self(path: Path = SELF_MANIFEST) -> SelfCheckResult:
    """Compare the running package code against the recorded self-manifest."""
    if not path.exists():
        return SelfCheckResult(ok=False, missing=["self_manifest.json"])
    baseline: dict[str, str] = json.loads(path.read_text())
    current = compute_self_fingerprint()

    changed = sorted(f for f in baseline if f in current and current[f] != baseline[f])
    missing = sorted(f for f in baseline if f not in current)
    added = sorted(f for f in current if f not in baseline)
    ok = not (changed or missing or added)
    return SelfCheckResult(ok=ok, changed=changed, missing=missing, added=added)
