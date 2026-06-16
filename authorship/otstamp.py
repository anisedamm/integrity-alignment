"""OpenTimestamps hook: anchor the ledger to Bitcoin time, where the net allows.

This is the upgrade path for the honest limit federation and the git anchor both
name: a git commit date is a *self/host* witness, but a Bitcoin-anchored timestamp
is a witness no party controls. OpenTimestamps provides exactly that, for free.

The hook is wired but **dormant until activated in an open environment** - it makes
a network call to public OTS calendars, which are unreachable from some sandboxes
(this build among them). It never crashes when offline: it reports the calendars it
could not reach and returns no proof, rather than faking one (the cardinal rule).

What it does, precisely:
  * `stamp_digest(sha256_hex)` submits the 32-byte digest to OTS calendars over
    their published HTTP API (`POST /digest`) and stores each calendar's response -
    a *pending* attestation that commits your digest now and upgrades to a Bitcoin
    block attestation later.
  * `stamp_head(ledger)` stamps the chain head hash (which commits to the whole
    ledger) and writes a proof sidecar.

What it does NOT do: assemble a spec-complete `.ots` file or verify the Bitcoin
attestation - that is delegated to the `opentimestamps` client
(`pip install opentimestamps`, then `ots verify`). `anchors.verify_anchor`
recognises an `ots:` anchor and says so rather than guessing. Pure standard library.
"""

from __future__ import annotations

import base64
import json
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

# Public OpenTimestamps calendars (submitting to several is the norm).
DEFAULT_CALENDARS = [
    "https://alice.btc.calendar.opentimestamps.org",
    "https://bob.btc.calendar.opentimestamps.org",
    "https://finney.calendar.eternitywall.com",
]


@dataclass
class StampResult:
    digest: str
    proofs: dict[str, str] = field(default_factory=dict)   # calendar -> base64 pending proof
    errors: dict[str, str] = field(default_factory=dict)   # calendar -> why it failed
    stamped_at: str = ""

    @property
    def ok(self) -> bool:
        return bool(self.proofs)

    @property
    def summary(self) -> str:
        if self.ok:
            return (
                f"OTS: digest {self.digest[:12]}.. submitted to {len(self.proofs)} "
                f"calendar(s) - pending Bitcoin attestation"
            )
        return (
            "OTS: no calendar reachable (dormant - activate in an environment with "
            f"network access). tried: {sorted(self.errors)}"
        )


def stamp_digest(
    sha256_hex: str,
    *,
    calendars: list[str] | None = None,
    timeout: float = 10.0,
) -> StampResult:
    """Submit a 32-byte sha256 digest to OTS calendars; collect pending proofs."""
    raw = bytes.fromhex(sha256_hex)
    if len(raw) != 32:
        raise ValueError("OpenTimestamps stamps a 32-byte sha256 digest")
    result = StampResult(digest=sha256_hex, stamped_at=datetime.now(timezone.utc).isoformat())
    for cal in calendars or DEFAULT_CALENDARS:
        url = cal.rstrip("/") + "/digest"
        req = urllib.request.Request(
            url, data=raw, method="POST",
            headers={
                "Accept": "application/vnd.opentimestamps.v1",
                "User-Agent": "authorship-ots-hook",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
            result.proofs[cal] = base64.b64encode(body).decode("ascii")
        except Exception as exc:  # noqa: BLE001 - offline must degrade, not crash
            result.errors[cal] = f"{type(exc).__name__}: {exc}"
    return result


def write_proof(result: StampResult, path: str | Path) -> Path:
    """Persist a stamp result as a JSON proof sidecar."""
    path = Path(path)
    path.write_text(
        json.dumps(
            {
                "format": "authorship-ots-pending/1",
                "digest": result.digest,
                "stamped_at": result.stamped_at,
                "calendars": result.proofs,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def stamp_head(ledger, *, out: str | Path | None = None, timeout: float = 10.0) -> StampResult:
    """Stamp a ledger's chain head hash (which commits to the whole ledger)."""
    result = stamp_digest(ledger.head_hash, timeout=timeout)
    if result.ok and out is not None:
        write_proof(result, out)
    return result
