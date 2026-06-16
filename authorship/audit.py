"""One-call integrity audit: run every check at once, report one verdict.

The system has several independent guarantees - the chain is intact, signatures
verify, nothing trustworthy has been retracted out from under you, and the
published manifest still matches the ledger. Run separately, any one is easy to
forget; a forgotten check is its own false green. `audit_ledger` composes them
into a single report with a single exit status.

It adds one guarantee the individual commands could not: **manifest freshness**.
If the ledger has grown since `MANIFEST.md` was last written, the public record
no longer matches the private one - the head hash in the manifest won't equal the
ledger's. That drift is surfaced, so a defensive-publication record cannot quietly
fall behind what it is supposed to attest.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .ledger import ChainVerification, Ledger
from .revocation import ResweepReport, resweep

_HEAD_RE = re.compile(r"chain head hash:\s*`([0-9a-f]+)`")


@dataclass
class LedgerAudit:
    chain: ChainVerification
    standing: ResweepReport
    manifest_current: bool | None   # None when there is no manifest to compare

    @property
    def ok(self) -> bool:
        # A non-clean standing (something retracted) is legitimate, not a failure;
        # a broken chain, a bad signature, or a stale manifest are failures.
        return (
            self.chain.ok
            and self.chain.signatures_ok
            and self.manifest_current is not False
        )

    @property
    def summary(self) -> str:
        chain = (
            f"OK ({self.chain.signed}/{self.chain.n_records} signed)"
            if self.chain.ok
            else f"BROKEN - {self.chain.reason}"
        )
        if self.manifest_current is None:
            manifest = "not present"
        elif self.manifest_current:
            manifest = "current"
        else:
            manifest = "STALE - re-run `manifest` to republish"
        return (
            f"chain:    {chain}\n"
            f"standing: {self.standing.summary}\n"
            f"manifest: {manifest}\n"
            f"verdict:  {'OK' if self.ok else 'ATTENTION NEEDED'}"
        )


def audit_ledger(
    ledger: Ledger,
    *,
    manifest_path: str | Path | None = None,
    expected_public_key: str | None = None,
) -> LedgerAudit:
    """Verify the chain (+ signatures), compute standing, and check the manifest."""
    chain = ledger.verify(expected_public_key=expected_public_key)
    standing = resweep(ledger)

    manifest_current: bool | None = None
    if manifest_path is not None:
        p = Path(manifest_path)
        if p.exists():
            m = _HEAD_RE.search(p.read_text())
            manifest_current = bool(m and m.group(1) == ledger.head_hash)

    return LedgerAudit(chain=chain, standing=standing, manifest_current=manifest_current)
