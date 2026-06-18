"""Manifest: turn the private chain into public, real-world proof.

Priority is protected here by *publication*, not secrecy. A secret record proves
nothing to anyone else; a published one establishes "this existed, as mine, by
this date" the moment a witness you do not control sees it. That is **defensive
publication** - the open counterpart to a patent's disclosure - and it is how
this framework protects your information without hiding it from the science it
should feed.

The manifest is a single, shareable document. Its load-bearing line is the
**chain head hash**: because every record is chained, that one hash commits to
the entire ledger. Anchor *it* to an external timestamp and the whole history is
anchored at once. Concretely:

  * commit the manifest to git and push - the commit graph is an independent,
    externally-timestamped witness (this repo does exactly that);
  * or stamp the head hash with OpenTimestamps / an RFC-3161 TSA;
  * or post the head hash anywhere public and dated.

Re-deriving the manifest later and finding the same head hash proves the record
has not been altered since it was anchored.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from .alignment import alignment_of
from .coherence import corpus_coherence
from .ledger import GENESIS_HASH, Ledger, NON_WORK_KINDS
from .revocation import disputed_ids, resweep
from .streams import stream_view


def _short(h: str, n: int = 12) -> str:
    return h[:n] + "..." if len(h) > n else h


def build_manifest(ledger: Ledger, *, generated_at: str | None = None) -> str:
    """Render a publishable Markdown manifest of the whole ledger."""
    stamp = generated_at or datetime.now(timezone.utc).isoformat()
    v = ledger.verify()
    head = ledger.head_hash
    keys = sorted({r.public_key for r in ledger.records if r.public_key})
    sweep = resweep(ledger)
    disputed = sorted(disputed_ids(ledger))
    coh = corpus_coherence(ledger)
    sv = stream_view(ledger)

    lines = [
        "# Authorship manifest — defensive publication",
        "",
        "This document is a tamper-evident, timestamped record of original",
        "authorship. It is published openly: the goal is to establish priority",
        "*and* keep the information available to science, not to hide it.",
        "",
        f"- generated_at: `{stamp}`",
        f"- records: **{len(ledger.records)}**",
        f"- chain head hash: `{head}`",
        f"- chain status: **{'intact' if v.ok else 'BROKEN: ' + v.reason}**",
        f"- signatures: **{v.signed}/{len(ledger.records)}** "
        + ("valid" if v.signatures_ok else "**INVALID**"),
        f"- standing: **{'all active' if (sweep.clean and not disputed) else sweep.summary}**"
        + (f"; disputed (forked): {disputed}" if disputed else ""),
        f"- corpus coherence: **{coh.coherence:.2f}** "
        f"({coh.largest_web}/{coh.pieces} in one web; {coh.components} component(s))"
        + (f"; islands: {coh.isolated}" if coh.isolated else ""),
        "- information types: "
        + ", ".join(
            f"{t}×{n}"
            for t, n in sorted(Counter(r.info_type or "unknown" for r in ledger.records).items())
        ),
        f"- streams: human×{len(sv.human)}, mirror×{len(sv.mirror)}, "
        f"collaboration×{len(sv.collaboration)} (parallelism {sv.parallelism:.2f})",
    ]
    if keys:
        lines.append("- signing public key(s) — verify against these:")
        lines += [f"  - `{k}`" for k in keys]
    else:
        lines.append(
            "- signing: none yet. Run `python -m authorship keygen` then re-imprint "
            "with `--sign` to make records provably yours."
        )
    lines += [
        "",
        "Anchor the chain head hash above to a witness you do not control (commit",
        "this file to git, or stamp the hash with OpenTimestamps / an RFC-3161",
        "TSA) to turn 'recorded' into real-world provable 'recorded by this date'.",
        "",
        "| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | align | anchor |",
        "|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|-------|--------|",
    ]
    for i, r in enumerate(ledger.records):
        anchor = r.external_anchor or "—"
        signed = "✓" if r.author_signature else "—"
        lic = r.license or "—"
        if r.kind in NON_WORK_KINDS:
            align = "—"
        else:
            a = alignment_of(r.id, ledger)
            align = f"{a.value:.2f}/{a.influence}"
        lines.append(
            f"| {i} | `{r.id}` | {r.title} | {r.author} | {r.source} | {r.kind} "
            f"| {lic} | {r.recorded_at} | `{_short(r.content_hash)}` | {signed} "
            f"| {align} | `{anchor}` |"
        )

    lines += [
        "",
        "## How to verify",
        "",
        "```bash",
        "python -m authorship verify     # recompute the chain; any edit breaks it",
        "python -m authorship manifest   # re-derive this file; head hash must match",
        "```",
        "",
        "A record's `source` says how it was produced (author vs mirror); its",
        "`owner` says who holds priority. A mirror-produced record names the",
        "author-information it reflects in its lineage, so a reflection can never",
        "be read as an origination.",
        "",
        "`align` is `value/influence` — `value = purpose x truth` (descriptive,",
        "corpus-coherence, not absolute truth) and `influence` is how many",
        "downstream pieces build on it. Truth solidifies only on distinct independent",
        "voices (outputs of one mirror collapse; a pure mirror reflecting a piece only",
        "expresses that truth exists); it is shown, never enforced.",
    ]
    return "\n".join(lines) + "\n"


def write_manifest(ledger: Ledger, path, *, generated_at: str | None = None) -> str:
    """Write the manifest to `path` and return its text."""
    from pathlib import Path

    text = build_manifest(ledger, generated_at=generated_at)
    Path(path).write_text(text, encoding="utf-8")
    return text
