"""Integrity question gates: the load-bearing questions, one verdict each.

`signal` collapses the whole system to one bit (integrity x direction) and `audit`
reports three lines. Neither lets you see *which* integrity question is failing, or
what a passing answer actually proves. This module poses the load-bearing integrity
questions one at a time - each as a named gate with its own verdict.

Every gate carries the repo's spine on its face: **a check is a proxy, not a proof,
so tell the truth about the gap.** A gate states what a pass *proves* and the *gap*
it leaves - so a green answer can never quietly wear more authority than it has.

The gates split along the framework's own fault line:

  * **blocking** gates ask whether the backing is *sound* - the chain is intact,
    signatures verify, the auditor's own code is untampered, anchors resolve, every
    work names its source, the published record matches the private one. A failsafe
    is trustworthy or it is not, so a failed blocking gate fails the build. These are
    exactly the guarantees `signal` and `audit` already enforce, decomposed into
    individually-answerable questions.
  * **advisory** gates ask *standing* questions whose honest answer may legitimately
    be "no" - is anything retracted, is a contradiction open, does every reflection
    declare its lineage. A retraction or a declared dispute is not a failure; it is
    the record telling the truth about itself. These never block - the neutrality
    rule: surface the gap, never impede the human work of resolving it.

Pure standard library.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .anchors import verify_ledger_anchors
from .ledger import Ledger, NON_WORK_KINDS
from .provenance import REFLECTING_SOURCES
from .revocation import disputed_ids, resweep
from .selfcheck import verify_self

# The manifest's load-bearing line, written by manifest.py and parsed by audit.py.
# Matched here too so the "public record matches private" gate reads the same line.
_HEAD_RE = re.compile(r"chain head hash:\s*`([0-9a-f]+)`")

_MARK = {True: "✓", False: "✗", None: "?"}   # ✓ / ✗ / ?


@dataclass
class GateResult:
    """One integrity question, answered - honest about proof vs. the gap."""

    id: str
    question: str            # the integrity question, in plain words
    passed: bool | None      # True hold / False fail / None not-applicable here
    blocking: bool           # does a failed answer fail the build?
    proves: str              # what a passing answer establishes (the proxy)
    gap: str                 # what it does NOT establish (proxy, not proof)
    detail: str = ""         # the specifics behind the answer

    @property
    def status(self) -> str:
        return {True: "PASS", False: "FAIL", None: "N/A"}[self.passed]

    @property
    def blocks(self) -> bool:
        """A blocking gate whose answer is a definite 'no' (N/A never blocks)."""
        return self.blocking and self.passed is False

    @property
    def line(self) -> str:
        tag = "gate" if self.blocking else "advisory"
        suffix = f"  -  {self.detail}" if self.detail else ""
        return f"{_MARK[self.passed]} {tag:<8} {self.question}{suffix}"


@dataclass
class GateReport:
    results: list[GateResult] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Green unless a blocking gate is a definite 'no'."""
        return not any(g.blocks for g in self.results)

    @property
    def blocking(self) -> list[GateResult]:
        return [g for g in self.results if g.blocking]

    @property
    def failures(self) -> list[GateResult]:
        return [g for g in self.results if g.blocks]

    @property
    def advisories(self) -> list[GateResult]:
        """Advisory gates whose honest answer is 'no' - surfaced, never blocking."""
        return [g for g in self.results if not g.blocking and g.passed is False]

    @property
    def summary(self) -> str:
        held = [g for g in self.blocking if not g.blocks]
        lines = ["== integrity question gates =="]
        lines += [f"  {g.line}" for g in self.results]
        verdict = "PASS" if self.ok else "FAIL"
        tail = f"{len(held)}/{len(self.blocking)} blocking gate(s) hold"
        if self.advisories:
            tail += f"; {len(self.advisories)} advisory note(s)"
        if not self.ok:
            tail += " - failed: " + ", ".join(g.id for g in self.failures)
        lines.append(f"verdict: {verdict} - {tail}")
        return "\n".join(lines)


def _manifest_current(manifest_path: str | Path | None, head_hash: str) -> bool | None:
    """True/False if a manifest is present and (does/doesn't) match the head; None if absent."""
    if manifest_path is None:
        return None
    p = Path(manifest_path)
    if not p.exists():
        return None
    m = _HEAD_RE.search(p.read_text())
    return bool(m and m.group(1) == head_hash)


def run_gates(
    ledger: Ledger,
    *,
    repo: str = ".",
    manifest_path: str | Path | None = None,
    expected_public_key: str | None = None,
    run_self_check: bool = True,
) -> GateReport:
    """Pose every integrity question against `ledger` in its environment.

    `expected_public_key` pins identity (a foreign signature then fails the
    signatures gate). `run_self_check` can be turned off in unit tests that are not
    exercising the auditor's self-integrity gate (it reads global package state).
    """
    results: list[GateResult] = []

    # --- blocking: is the backing sound? ---
    chain = ledger.verify(expected_public_key=expected_public_key)
    results.append(GateResult(
        id="chain-intact",
        question="Is the record untampered?",
        passed=chain.ok,
        blocking=True,
        proves="relative order + immutability - no entry can change without breaking every link after it",
        gap="not absolute wall-clock time on its own; that needs an external anchor (next gate but one)",
        detail=(f"chain intact across {chain.n_records} record(s)"
                if chain.ok else chain.reason),
    ))

    pinned = " (pinned to the published key)" if expected_public_key else ""
    results.append(GateResult(
        id="signatures-valid",
        question="Does every signature verify (and, if pinned, under the published key)?",
        passed=chain.signatures_ok,
        blocking=True,
        proves="who wrote each signed record - identity is bound into the chained hash",
        gap="an unsigned record asserts no identity; a forger can re-sign a tampered chain "
            "under their own key - pin to the key you published (--pubkey/--key)",
        detail=(f"{chain.signed}/{chain.n_records} record(s) signed; "
                + ("all present signatures verify" + pinned
                   if chain.signatures_ok else chain.reason)),
    ))

    if run_self_check:
        sc = verify_self()
        results.append(GateResult(
            id="self-untampered",
            question="Is the auditor's own code untampered?",
            passed=sc.ok,
            blocking=True,
            proves="the running framework matches its committed fingerprint (self_manifest.json)",
            gap="tamper-evident, not tamper-proof - it bottoms out in a human reading the diff "
                "that set the fingerprint, in the open",
            detail=sc.summary,
        ))

    anchors = verify_ledger_anchors(ledger, repo)
    broken = [rid for rid, s in anchors if s.resolved is False]
    unverified = [rid for rid, s in anchors if s.resolved is None]
    if not anchors:
        anchor_detail = "no external anchors on file (priority rests on the chain's relative order alone)"
    else:
        anchor_detail = (f"{len(anchors)} anchor(s): {len(broken)} broken, "
                         f"{len(unverified)} unverified-here")
        if broken:
            anchor_detail += f" {broken}"
    results.append(GateResult(
        id="anchors-resolve",
        question="Does every external anchor resolve to its witness?",
        passed=not broken,
        blocking=True,
        proves="each anchor ties its record to a witness whose clock you do not control "
               "(git commit dates resolve here)",
        gap="schemes that need a network service (OpenTimestamps / a TSA) are reported "
            "unverified-here, never faked",
        detail=anchor_detail,
    ))

    works = [r for r in ledger.records if r.kind not in NON_WORK_KINDS]
    unattributed = [r.id for r in works if not (r.author and r.source)]
    results.append(GateResult(
        id="provenance-named",
        question="Does every piece of work name its source?",
        passed=not unattributed,
        blocking=True,
        proves="each work names an owner (author) and how it was produced (source) - "
               "an attestation, recorded immutably",
        gap="source is an attestation, not a forensic finding - no system can prove which "
            "words a human versus a mirror produced",
        detail=(f"{len(works)} work record(s); all name a source"
                if not unattributed else f"unattributed: {unattributed}"),
    ))

    fresh = _manifest_current(manifest_path, ledger.head_hash)
    results.append(GateResult(
        id="manifest-fresh",
        question="Does the public record still match the private one?",
        passed=fresh,
        blocking=True,
        proves="the published manifest's head hash equals the ledger head - one hash "
               "commits to the entire chained history",
        gap="freshness only; the manifest inherits the chain's own limits on proving absolute time",
        detail={True: "manifest head matches the ledger",
                False: "STALE - the ledger has grown since the manifest; re-run `manifest`",
                None: "no manifest to compare"}[fresh],
    ))

    # --- advisory: standing questions whose honest answer may be 'no' ---
    sweep = resweep(ledger)
    results.append(GateResult(
        id="standing-clean",
        question="Is anything retracted or lineage-tainted?",
        passed=sweep.clean,
        blocking=False,
        proves="surfaces withdrawn or lineage-tainted threads so none is relied on silently",
        gap="a retraction is legitimate, not a failure - a human decides what a withdrawn thread means",
        detail=sweep.summary,
    ))

    disputed = sorted(disputed_ids(ledger))
    results.append(GateResult(
        id="no-open-disputes",
        question="Are there unresolved contradictions?",
        passed=not disputed,
        blocking=False,
        proves="surfaces declared contradictions where neither side is definitively held",
        gap="a standing dispute is legitimate - the auditor records the fork; a human resolves who is right",
        detail=("no open disputes" if not disputed else f"contested: {disputed}"),
    ))

    ungrounded = [r.id for r in works if r.source in REFLECTING_SOURCES and not r.parents]
    results.append(GateResult(
        id="lineage-grounded",
        question="Does every reflection (mirror / external) declare its lineage?",
        passed=not ungrounded,
        blocking=False,
        proves="a reflection that names its parents cannot be silently promoted to an origination",
        gap="the recorder warns, never blocks - recording the missing lineage beats hiding it",
        detail=("all reflections declare a lineage" if not ungrounded
                else f"reflections without parents: {ungrounded}"),
    ))

    return GateReport(results=results)
