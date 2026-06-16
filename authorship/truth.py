"""Truth as completeness: how much of the puzzle is definitively assembled.

Not "truth = 1" (absolute), but "how many definitive, mutually-aligned pieces do
we hold, of the elements the whole logical truth needs?" - and, per piece, "does
this get me closer to 1?" Truth is *proportional*: it rises as the author and its
mirror fit aligned pieces together, and 1.0 is approached, never asserted.

The logical structure - which records resolve which elements, the thread of
conclusions (`requires`), and known contradictions - lives in an authored
**frame** (a JSON map of the puzzle). The system does not invent pieces; it
measures the ones humans and their mirror assemble, and checks that each one
*aligns*:

  * a piece counts only if it is **held** - established in a sound ledger,
    attributed, and neither retracted nor lineage-tainted;
  * an element is **resolved** only if a held piece resolves it *and* the elements
    it depends on are themselves resolved (a conclusion needs its premises);
  * a contradiction between two held pieces **contests** their element - a forked
    thread holds no definitive truth until a human resolves it.

The denominator is the **currently-known** frame, which can grow as we learn we
need more pieces - so completeness is "of the known frame", and the model says so.

This is descriptive, never a gate (the auditor neither impedes nor speeds the
work of reaching the truth). Pure standard library.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .ledger import Ledger, RETRACTION_KIND
from .revocation import resweep


@dataclass
class TruthState:
    held_elements: list[str]            # elements definitively resolved
    contested: list[str]                # elements with an active contradiction
    unresolved: list[str]               # open questions / unmet threads
    total_elements: int

    @property
    def completeness(self) -> float:
        if self.total_elements == 0:
            return 0.0
        return round(len(self.held_elements) / self.total_elements, 4)

    @property
    def summary(self) -> str:
        c = self.completeness
        lines = [
            f"truth held = {len(self.held_elements)}/{self.total_elements} elements "
            f"= {c:.2f} of the known frame "
            f"(1.0 is approached as aligned pieces are added; the frame can grow)",
        ]
        if self.contested:
            lines.append(f"  contested (forked thread, needs a human): {self.contested}")
        if self.unresolved:
            lines.append(f"  still needed (open pieces): {self.unresolved}")
        return "\n".join(lines)


def load_frame(path: str | Path) -> dict:
    """Load the authored map of the puzzle (elements, threads, contradictions)."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def held_record_ids(ledger: Ledger) -> set[str]:
    """Records that count as definitive: sound, attributed, not retracted/tainted."""
    if not ledger.verify().ok:
        return set()                    # a corrupt corpus holds nothing definitively
    affected = resweep(ledger).affected
    return {
        r.id
        for r in ledger.records
        if r.kind != RETRACTION_KIND
        and r.id not in affected
        and r.author
        and r.source
    }


def assess_truth(
    ledger: Ledger,
    frame: dict,
    *,
    exclude: set[str] | None = None,
) -> TruthState:
    """Measure how much of the frame's truth is definitively held.

    `exclude` drops record ids from the held set (used to weigh one piece's
    marginal contribution).
    """
    exclude = exclude or set()
    held = held_record_ids(ledger) - exclude

    elements = {e["id"]: e for e in frame.get("elements", [])}

    # A contradiction between two held pieces contests the elements they resolve.
    contested_recs: set[str] = set()
    for pair in frame.get("contradictions", []):
        if len(pair) == 2 and pair[0] in held and pair[1] in held:
            contested_recs.update(pair)

    # Resolve to a fixpoint: an element holds when a held, uncontested piece
    # resolves it AND every element it requires already holds (the thread).
    resolved: set[str] = set()
    changed = True
    while changed:
        changed = False
        for eid, e in elements.items():
            if eid in resolved:
                continue
            resolvers = [
                rid for rid in e.get("resolved_by", [])
                if rid in held and rid not in contested_recs
            ]
            if resolvers and all(req in resolved for req in e.get("requires", [])):
                resolved.add(eid)
                changed = True

    contested = sorted(
        eid for eid, e in elements.items()
        if eid not in resolved
        and any(rid in contested_recs for rid in e.get("resolved_by", []))
    )
    unresolved = sorted(set(elements) - resolved - set(contested))
    return TruthState(
        held_elements=sorted(resolved),
        contested=contested,
        unresolved=unresolved,
        total_elements=len(elements),
    )


def marginal_contribution(record_id: str, ledger: Ledger, frame: dict) -> float:
    """Does this piece get us closer to 1? The completeness it adds when held.

    >= 0 always (a piece never reduces held truth); > 0 means it advances the
    frame, 0 means it is not (yet) pulling its weight - duplicated, contested,
    or resolving nothing not already resolved.
    """
    with_piece = assess_truth(ledger, frame).completeness
    without_piece = assess_truth(ledger, frame, exclude={record_id}).completeness
    return round(with_piece - without_piece, 4)
