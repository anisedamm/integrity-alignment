"""Signal: the system's purpose, computed.

    signal(purpose) = alignment(integrity) x direction(truth)

The framework's reason to exist, made into one verdict. It is a *product*, so
both factors must hold - either alone is worthless:

  * **alignment(integrity)** - is the thing itself sound? The framework's own code
    matches its fingerprint (self-check), the chain is intact, and every signature
    verifies. An auditor that has been tampered with cannot vouch for anything.
  * **direction(truth)** - is it pointing at the truth? Every external anchor
    resolves to a real witness, and every record is attributed (it names an owner
    and how it was produced). Integrity aimed at nothing is not purpose.

When both hold, `signal = 1`: the system is a trustworthy backing - usable as
evidence, a code-integrity failsafe, an honest bookkeeper. If either fails,
`signal = 0`, and the verdict says which factor and why. No partial credit: a
failsafe that is "mostly" trustworthy is not one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .anchors import verify_ledger_anchors
from .ledger import Ledger, NON_WORK_KINDS
from .selfcheck import verify_self


@dataclass
class Signal:
    integrity: bool
    direction: bool
    integrity_reasons: list[str] = field(default_factory=list)
    direction_reasons: list[str] = field(default_factory=list)

    @property
    def value(self) -> float:
        return 1.0 if (self.integrity and self.direction) else 0.0

    @property
    def verdict(self) -> str:
        head = (
            f"signal = alignment(integrity)={int(self.integrity)} x "
            f"direction(truth)={int(self.direction)} = {self.value:.0f}"
        )
        if self.value:
            return head + "  ->  trustworthy backing for truth"
        why = self.integrity_reasons + self.direction_reasons
        return head + "  ->  NOT trustworthy: " + "; ".join(why)


def compute_signal(
    ledger: Ledger,
    *,
    repo: str = ".",
    run_self_check: bool = True,
) -> Signal:
    """Compute signal = integrity x direction for a ledger in its environment."""
    integrity_reasons: list[str] = []
    direction_reasons: list[str] = []

    # alignment(integrity): the system and its record are sound.
    chain = ledger.verify()
    if not chain.ok:
        integrity_reasons.append(f"chain/signatures broken ({chain.reason})")
    self_ok = True
    if run_self_check:
        sc = verify_self()
        self_ok = sc.ok
        if not sc.ok:
            integrity_reasons.append(sc.summary)
    integrity = chain.ok and self_ok

    # direction(truth): it points at real sources and names its provenance.
    anchors = verify_ledger_anchors(ledger, repo)
    broken = [rid for rid, s in anchors if s.resolved is False]
    if broken:
        direction_reasons.append(f"anchors do not resolve: {broken}")
    works = [r for r in ledger.records if r.kind not in NON_WORK_KINDS]
    unattributed = [r.id for r in works if not (r.author and r.source)]
    if unattributed:
        direction_reasons.append(f"records without attribution: {unattributed}")
    direction = not broken and not unattributed

    return Signal(
        integrity=integrity,
        direction=direction,
        integrity_reasons=integrity_reasons,
        direction_reasons=direction_reasons,
    )
