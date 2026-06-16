"""Corpus coherence: how much of the whole record hangs together as one web.

`truth.py` measures coherence against an *authored* frame. This measures it
straight from the ledger - the threads are not declared, they emerge from the
record itself:

  * **lineage** - a derivation is a thread to each parent it builds on;
  * **corroboration** - two pieces by *distinct* authors that overlap are a thread
    between them (independent agreement weaves them together).

Over that emergent graph of **held** pieces (sound, attributed, not
retracted/tainted), coherence is how much of the whole forms *one* connected web
rather than scattered islands - the universal-totality ideal being a single,
fully-connected puzzle. An isolated piece is not wrong; it is simply not yet woven
in. Descriptive, never a gate. Pure standard library.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .fingerprint import jaccard
from .ledger import Ledger
from .recognise import RECOGNITION_THRESHOLD
from .truth import held_record_ids


@dataclass
class CorpusCoherence:
    pieces: int                       # held pieces (nodes in the web)
    largest_web: int                  # size of the biggest connected component
    components: int                   # number of connected components (1 = one puzzle)
    isolated: list[str] = field(default_factory=list)  # pieces with no thread at all

    @property
    def coherence(self) -> float:
        """Fraction of the corpus in its single largest connected web."""
        if self.pieces == 0:
            return 0.0
        return round(self.largest_web / self.pieces, 4)

    @property
    def summary(self) -> str:
        lines = [
            f"corpus coherence = {self.coherence:.2f} "
            f"({self.largest_web}/{self.pieces} pieces in one web; "
            f"{self.components} component(s) - the ideal is one puzzle)",
        ]
        if self.isolated:
            lines.append(f"  islands (not yet woven in): {self.isolated}")
        lines.append(
            "  note: threads emerge from lineage + independent corroboration; "
            "coherence is of the current record, a fragment of the whole."
        )
        return "\n".join(lines)


def _overlaps(a, b) -> bool:
    return (
        a.content_hash == b.content_hash
        or a.normalized_hash == b.normalized_hash
        or jaccard(tuple(a.signature), tuple(b.signature)) >= RECOGNITION_THRESHOLD
    )


def corpus_coherence(ledger: Ledger) -> CorpusCoherence:
    """Measure coherence of the whole held corpus from its emergent threads."""
    held = held_record_ids(ledger)
    by_id = {r.id: r for r in ledger.records if r.id in held}
    nodes = list(by_id)
    adj: dict[str, set[str]] = {n: set() for n in nodes}

    # lineage threads: a derivation links to each held parent it builds on
    for rec in by_id.values():
        for parent in rec.parents:
            if parent in by_id:
                adj[rec.id].add(parent)
                adj[parent].add(rec.id)

    # corroboration threads: distinct authors whose pieces overlap
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            a, b = by_id[nodes[i]], by_id[nodes[j]]
            if a.author != b.author and _overlaps(a, b):
                adj[a.id].add(b.id)
                adj[b.id].add(a.id)

    # connected components
    seen: set[str] = set()
    largest = 0
    components = 0
    for start in nodes:
        if start in seen:
            continue
        components += 1
        size, stack = 0, [start]
        seen.add(start)
        while stack:
            size += 1
            for nb in adj[stack.pop()]:
                if nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        largest = max(largest, size)

    isolated = sorted(n for n in nodes if not adj[n])
    return CorpusCoherence(
        pieces=len(nodes),
        largest_web=largest,
        components=components,
        isolated=isolated,
    )
