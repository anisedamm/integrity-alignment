"""Truth as coherence: how much of the assembled picture holds together.

Not "how many elements do we still need" (a checklist of gaps), and not "truth =
1" (absolute). Truth here is the **coherence of the framework within the universal
totality of the correct puzzle of information threads**: of the pieces we have
*placed*, how much of the picture holds together as one correct, grounded,
contradiction-free web of threads.

The denominator is therefore the **assembled picture** - the elements a held piece
actually resolves - never a wishlist of what is missing. An element with no held
piece behind it is simply not part of the current picture; it is not counted
against it. What the model reports is:

  * **picture** - how many elements of the correct thread-web the picture
    currently *is* (held, grounded, uncontested);
  * **coherence** - of the placed elements, the fraction that hold together as
    grounded, uncontested threads (a dangling conclusion or a contradiction does
    not cohere);
  * **connectedness** - whether the coherent threads form *one* puzzle or several
    fragments (the universal totality is one fully-connected web).

A piece is **held** when it is sound, attributed, and neither retracted nor
tainted; an element is **grounded** only when the elements it depends on are
themselves coherent (a conclusion needs its premises, all the way down); a
contradiction between held pieces **contests** their element. Coherence is always
*of the current picture* - a fragment of the universal totality, never the whole
truth. Descriptive, never a gate. Pure standard library.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .ledger import Ledger, NON_WORK_KINDS
from .revocation import disputed_ids, resweep


@dataclass
class TruthState:
    coherent: list[str]            # elements that hold as grounded, uncontested threads
    contested: list[str]           # placed, but a contradiction forks them
    ungrounded: list[str]          # placed, but a premise does not hold (dangling)
    fragments: list[str]           # coherent, but outside the largest connected web
    largest_web: int               # size of the biggest connected coherent component
    considered: int                # placed elements: the assembled picture

    @property
    def picture(self) -> int:
        """How many elements of the correct thread-web the picture currently is."""
        return len(self.coherent)

    @property
    def coherence(self) -> float:
        """Of the placed elements, the fraction that hold together coherently."""
        if self.considered == 0:
            return 0.0
        return round(len(self.coherent) / self.considered, 4)

    @property
    def connectedness(self) -> float:
        """Whether the coherent threads form one puzzle (1.0) or several."""
        if not self.coherent:
            return 0.0
        return round(self.largest_web / len(self.coherent), 4)

    @property
    def summary(self) -> str:
        lines = [
            f"this picture currently is {self.picture} coherent element(s) of the "
            f"correct thread-web",
            f"  coherence    = {self.coherence:.2f} "
            f"(of {self.considered} placed, how many hold together as grounded, "
            f"uncontested threads)",
            f"  connectedness = {self.connectedness:.2f} "
            f"({self.largest_web} in the largest web; the ideal is one puzzle, not many)",
        ]
        if self.contested:
            lines.append(f"  contested (forked, needs a human): {self.contested}")
        if self.ungrounded:
            lines.append(f"  ungrounded (a premise does not hold): {self.ungrounded}")
        if self.fragments:
            lines.append(f"  fragments (coherent but not yet woven in): {self.fragments}")
        lines.append(
            "  note: coherence is of the current picture - a fragment of the "
            "universal totality, never the whole truth."
        )
        return "\n".join(lines)


def load_frame(path: str | Path) -> dict:
    """Load the authored map of the puzzle (elements, threads, contradictions)."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def held_record_ids(ledger: Ledger) -> set[str]:
    """Records that count as definitive: sound, attributed, not retracted/tainted."""
    if not ledger.verify().ok:
        return set()
    excluded = resweep(ledger).affected | disputed_ids(ledger)
    return {
        r.id
        for r in ledger.records
        if r.kind not in NON_WORK_KINDS
        and r.id not in excluded
        and r.author
        and r.source
    }


def assess_truth(
    ledger: Ledger,
    frame: dict,
    *,
    exclude: set[str] | None = None,
) -> TruthState:
    """Measure the coherence of the assembled picture against the frame's threads."""
    exclude = exclude or set()
    held = held_record_ids(ledger) - exclude
    elements = {e["id"]: e for e in frame.get("elements", [])}

    contested_recs: set[str] = set()
    for pair in frame.get("contradictions", []):
        if len(pair) == 2 and pair[0] in held and pair[1] in held:
            contested_recs.update(pair)

    def has_held_resolver(e: dict) -> bool:
        return any(rid in held for rid in e.get("resolved_by", []))

    def has_uncontested_resolver(e: dict) -> bool:
        return any(rid in held and rid not in contested_recs for rid in e.get("resolved_by", []))

    # The assembled picture: elements an actually-held piece stands behind.
    considered = [eid for eid, e in elements.items() if has_held_resolver(e)]

    # Coherence fixpoint: an element coheres when it has an uncontested held
    # resolver AND every element it requires already coheres (the thread grounds).
    coherent: set[str] = set()
    changed = True
    while changed:
        changed = False
        for eid in considered:
            if eid in coherent:
                continue
            e = elements[eid]
            if has_uncontested_resolver(e) and all(
                req in coherent for req in e.get("requires", [])
            ):
                coherent.add(eid)
                changed = True

    contested = sorted(
        eid for eid in considered
        if eid not in coherent and not has_uncontested_resolver(elements[eid])
    )
    ungrounded = sorted(
        eid for eid in considered
        if eid not in coherent and has_uncontested_resolver(elements[eid])
    )

    # Connectedness: components of the coherent set linked by `requires` threads.
    adj: dict[str, set[str]] = {eid: set() for eid in coherent}
    for eid in coherent:
        for req in elements[eid].get("requires", []):
            if req in coherent:
                adj[eid].add(req)
                adj[req].add(eid)
    largest_web = 0
    seen: set[str] = set()
    for start in coherent:
        if start in seen:
            continue
        comp, stack = 0, [start]
        seen.add(start)
        while stack:
            comp += 1
            for nb in adj[stack.pop()]:
                if nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        largest_web = max(largest_web, comp)

    fragments = []  # coherent elements outside the largest component
    if coherent:
        # recompute component membership to identify the largest one
        comp_of: dict[str, int] = {}
        cid = 0
        seen.clear()
        for start in coherent:
            if start in seen:
                continue
            stack, members = [start], []
            seen.add(start)
            while stack:
                x = stack.pop()
                members.append(x)
                for nb in adj[x]:
                    if nb not in seen:
                        seen.add(nb)
                        stack.append(nb)
            for m in members:
                comp_of[m] = cid
            cid += 1
        from collections import Counter
        if comp_of:
            biggest = Counter(comp_of.values()).most_common(1)[0][0]
            fragments = sorted(e for e, c in comp_of.items() if c != biggest)

    return TruthState(
        coherent=sorted(coherent),
        contested=contested,
        ungrounded=ungrounded,
        fragments=fragments,
        largest_web=largest_web,
        considered=len(considered),
    )


@dataclass
class FrontierElement:
    id: str
    question: str
    depth: int                 # longest requires-chain beneath it (thread of conclusions)
    rests_on: list[str]        # its direct prerequisites
    reachable: bool            # every prerequisite already coheres (the ground beneath holds)

    @property
    def line(self) -> str:
        rests = ", ".join(self.rests_on) if self.rests_on else "nothing (a root question)"
        return f"    [depth {self.depth}] {self.id} — {self.question}\n              rests on: {rests}"


@dataclass
class Frontier:
    at_edge: list[FrontierElement] = field(default_factory=list)   # unplaced, ground beneath holds
    beyond: list[FrontierElement] = field(default_factory=list)    # unplaced, a premise does not yet cohere

    @property
    def empty(self) -> bool:
        return not self.at_edge and not self.beyond

    @property
    def summary(self) -> str:
        if self.empty:
            return ("frontier: the picture has no open edge in this frame "
                    "(every mapped element is placed).")
        lines = ["frontier — open questions the coherent web reaches toward "
                 "(described, never counted against truth):"]
        lines.append("  at the edge (ground beneath holds):")
        lines += [e.line for e in self.at_edge] or ["    (none)"]
        if self.beyond:
            lines.append("  beyond (a prerequisite does not yet cohere):")
            lines += [e.line for e in self.beyond]
        lines.append("  note: the frontier is only as complete as the authored frame - "
                     "the open edges mapped so far, never a claim to enumerate the unknown.")
        return "\n".join(lines)


def _element_depths(elements: dict) -> dict[str, int]:
    """Longest `requires`-chain beneath each element (the thread of conclusions).
    Roots are depth 0; unknown (dangling) requirements are ignored; a back-edge in a
    malformed cyclic frame is broken rather than looped."""
    memo: dict[str, int] = {}

    def depth(eid: str, visiting: frozenset) -> int:
        if eid in memo:
            return memo[eid]
        if eid in visiting:            # a cycle in an authored frame: do not loop
            return 0
        reqs = [r for r in elements[eid].get("requires", []) if r in elements]
        d = 0 if not reqs else 1 + max(depth(r, visiting | {eid}) for r in reqs)
        memo[eid] = d
        return d

    return {eid: depth(eid, frozenset()) for eid in elements}


def frontier(ledger: Ledger, frame: dict) -> Frontier:
    """Describe the open edge of the assembled picture: frame elements with no held
    resolver, split into those the coherent web already reaches (`at_edge`) and those
    still resting on un-cohered ground (`beyond`). Descriptive - it names what
    `assess_truth` rightly drops (an unplaced element is not a gap), and never changes
    the truth measure."""
    elements = {e["id"]: e for e in frame.get("elements", [])}
    held = held_record_ids(ledger)
    coherent = set(assess_truth(ledger, frame).coherent)
    depths = _element_depths(elements)

    at_edge: list[FrontierElement] = []
    beyond: list[FrontierElement] = []
    for eid, e in elements.items():
        if any(rid in held for rid in e.get("resolved_by", [])):
            continue                   # already placed - in the picture, not on its edge
        reqs = list(e.get("requires", []))
        reachable = all(r in coherent for r in reqs)
        fe = FrontierElement(
            id=eid, question=e.get("question", eid), depth=depths.get(eid, 0),
            rests_on=reqs, reachable=reachable,
        )
        (at_edge if reachable else beyond).append(fe)

    at_edge.sort(key=lambda f: (f.depth, f.id))
    beyond.sort(key=lambda f: (f.depth, f.id))
    return Frontier(at_edge=at_edge, beyond=beyond)


def marginal_contribution(record_id: str, ledger: Ledger, frame: dict) -> int:
    """How many coherent elements of the picture this piece is responsible for.

    The drop in the coherent-element count if this piece were not held - i.e. how
    much of the current correct thread-web rests on it. 0 means it adds no
    coherent element another held piece does not already carry.
    """
    full = assess_truth(ledger, frame).picture
    without = assess_truth(ledger, frame, exclude={record_id}).picture
    return full - without
