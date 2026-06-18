"""An algebra of concept units: composition over an authored prerequisite order.

A *concept unit* is an atomic piece of understanding - "solving linear
equations", "factoring" - and concepts do not stand alone: each one rests on the
ones it presupposes. Declare those prerequisite edges and the units stop being a
list and become an **algebraic structure** you can compute with, the same way
`licenses.py` turns a pile of license strings into a restrictiveness lattice.

The carrier is the set of **prerequisite-closed sets** of units (down-sets of the
prerequisite order). Each unit `u` names the principal closed set `closure(u)` -
`u` together with everything it transitively requires - and the operations are the
lattice's:

  * **combine**  (join, the least upper bound):  closure(a) ∪ closure(b).
    "to grasp both, you must hold the union of what they rest on."
  * **common**   (meet, the greatest lower bound): closure(a) ∩ closure(b).
    "the shared foundation the two concepts are both built on."
  * **precedes** (the order ≤):  closure(a) ⊆ closure(b).
    "a is a prerequisite of b - learning b already entails learning a."

Closed sets are closed under both union and intersection, so these stay inside
the carrier: `(units, combine, common)` is a bounded distributive lattice, with
the empty concept as ⊥ and the whole domain as ⊤. The operators are exposed on
`Concept` as `|`, `&`, `<=`, so the algebra reads like algebra:

    >>> alg = load_units("concept_units.json")
    >>> alg.unit("variable") <= alg.unit("linear-equation")   # a prerequisite of?
    True
    >>> (alg.unit("factoring") | alg.unit("radical")).order    # learn-in-this-order
    ['number', 'operation', 'variable', 'expression', 'exponent', ...]

The same humility the rest of the framework runs on applies here. The operations
are **exact** - they are proofs about the structure - but the structure is an
**authored map**: a human declared which concept rests on which, and that map is a
proxy for the real shape of the subject, not the subject itself (carries its
provenance, like every threshold here). And a malformed map does not get silently
patched: a prerequisite **cycle** (a needs b, b needs a) or a **dangling** edge (a
requirement that names no known unit) leaves the order ill-defined, so it is
**surfaced** - `validate_units` reports it and `ConceptAlgebra` refuses to build -
exactly as two conflicting copyleft terms surface rather than being silently
picked. The derived readings (`order`, `learning_order`) are descriptive, never a
gate. Pure standard library.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ConceptUnit:
    """One atomic concept and the concepts it directly rests on."""

    id: str
    name: str
    requires: tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class Concept:
    """An element of the algebra: a prerequisite-closed set of units.

    Carries a back-reference to its algebra (excluded from equality/hashing, so
    two concepts are equal exactly when they cover the same units) for rendering
    and to refuse cross-algebra operations.
    """

    units: frozenset[str]
    algebra: "ConceptAlgebra" = field(compare=False, repr=False)

    # --- the algebra, as operators ---------------------------------------
    def __or__(self, other: "Concept") -> "Concept":
        """combine / join: the concept that rests on the union of both."""
        self._same_algebra(other)
        return Concept(self.units | other.units, self.algebra)

    def __and__(self, other: "Concept") -> "Concept":
        """common / meet: the shared foundation both rest on."""
        self._same_algebra(other)
        return Concept(self.units & other.units, self.algebra)

    def __le__(self, other: "Concept") -> bool:
        """precedes: is this a prerequisite of (entailed by) `other`?"""
        self._same_algebra(other)
        return self.units <= other.units

    def __lt__(self, other: "Concept") -> bool:
        self._same_algebra(other)
        return self.units < other.units

    def __contains__(self, unit_id: str) -> bool:
        return unit_id in self.units

    def _same_algebra(self, other: "Concept") -> None:
        if other.algebra is not self.algebra:
            raise ValueError("cannot compose concepts from different algebras")

    # --- views (descriptive) --------------------------------------------
    @property
    def order(self) -> list[str]:
        """A prerequisite-respecting order over the concept's units - one valid
        sequence in which they could be learned (deterministic; ids break ties)."""
        return self.algebra.learning_order(self.units)

    @property
    def tip(self) -> list[str]:
        """The maximal units - those nothing else in the concept requires. The
        'headline' concepts; everything else is here only as their groundwork."""
        needed = {
            req
            for uid in self.units
            for req in self.algebra.units[uid].requires
            if req in self.units
        }
        return sorted(self.units - needed)

    @property
    def summary(self) -> str:
        names = ", ".join(self.algebra.units[u].name for u in self.order)
        return f"{len(self.units)} unit(s): {names}" if self.units else "the empty concept"


def validate_units(raw: dict) -> list[str]:
    """Report what stops a unit map from forming a well-defined order.

    Surfaces, never resolves: **dangling** requirements (an edge to an unknown
    unit), **self-loops**, and prerequisite **cycles** (which leave the order
    undefined). An empty list means the map is a sound DAG. Descriptive - it is
    `ConceptAlgebra` that refuses to build on a non-empty report.
    """
    units = raw.get("units", [])
    ids = [u["id"] for u in units]
    issues: list[str] = []

    seen: set[str] = set()
    for uid in ids:
        if uid in seen:
            issues.append(f"duplicate unit id: {uid!r}")
        seen.add(uid)

    requires = {u["id"]: list(u.get("requires", [])) for u in units}
    for uid, reqs in requires.items():
        for r in reqs:
            if r == uid:
                issues.append(f"unit {uid!r} requires itself")
            elif r not in seen:
                issues.append(f"unit {uid!r} requires unknown unit {r!r} (dangling)")

    # Cycle detection over the known edges (ignore dangling, already reported).
    WHITE, GREY, BLACK = 0, 1, 2
    colour = {uid: WHITE for uid in seen}

    def walk(start: str) -> None:
        stack = [(start, iter(requires.get(start, ())))]
        colour[start] = GREY
        while stack:
            node, it = stack[-1]
            advanced = False
            for nxt in it:
                if nxt not in colour:
                    continue                       # dangling: reported above
                if colour[nxt] == GREY:
                    issues.append(f"prerequisite cycle through {nxt!r}")
                    continue
                if colour[nxt] == WHITE:
                    colour[nxt] = GREY
                    stack.append((nxt, iter(requires.get(nxt, ()))))
                    advanced = True
                    break
            if not advanced:
                colour[node] = BLACK
                stack.pop()

    for uid in seen:
        if colour[uid] == WHITE:
            walk(uid)

    # De-duplicate while preserving order (a cycle is found from several starts).
    out: list[str] = []
    for msg in issues:
        if msg not in out:
            out.append(msg)
    return out


@dataclass
class ConceptAlgebra:
    """A lattice of concept units over an authored prerequisite order.

    Build it from a `{units: [...]}` map (or via `load_units`). Construction
    **refuses a malformed map** - any cycle, dangling edge or self-loop raises,
    with the same message `validate_units` reports - so every operation below runs
    on a guaranteed sound DAG.
    """

    units: dict[str, ConceptUnit]
    domain: str = ""
    title: str = ""
    _closure: dict[str, frozenset[str]] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        for uid, u in self.units.items():
            self._closure[uid] = self._compute_closure(uid)

    def _compute_closure(self, uid: str) -> frozenset[str]:
        seen: set[str] = set()
        stack = [uid]
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(self.units[cur].requires)
        return frozenset(seen)

    # --- principal elements ---------------------------------------------
    def closure(self, unit_id: str) -> frozenset[str]:
        """`unit_id` and everything it transitively requires."""
        if unit_id not in self.units:
            raise KeyError(f"unknown concept unit: {unit_id!r}")
        return self._closure[unit_id]

    def unit(self, unit_id: str) -> Concept:
        """The principal concept named by a unit: its full prerequisite closure."""
        return Concept(self.closure(unit_id), self)

    @property
    def bottom(self) -> Concept:
        """⊥ - the empty concept (nothing required)."""
        return Concept(frozenset(), self)

    @property
    def top(self) -> Concept:
        """⊤ - the whole domain (every unit and its requirements)."""
        return Concept(frozenset(self.units), self)

    # --- operations ------------------------------------------------------
    def _as_concept(self, item) -> Concept:
        if isinstance(item, Concept):
            if item.algebra is not self:
                raise ValueError("cannot compose a concept from a different algebra")
            return item
        return self.unit(item)

    def combine(self, *items) -> Concept:
        """Join (∨): the concept resting on the union of all of these."""
        result = self.bottom
        for it in items:
            result = result | self._as_concept(it)
        return result

    def common(self, *items) -> Concept:
        """Meet (∧): the shared foundation common to all of these."""
        items = list(items)
        if not items:
            return self.bottom
        result = self._as_concept(items[0])
        for it in items[1:]:
            result = result & self._as_concept(it)
        return result

    def precedes(self, a: str, b: str) -> bool:
        """Order (≤): is `a` a prerequisite of `b`? (closure(a) ⊆ closure(b))."""
        return self.unit(a) <= self.unit(b)

    def independent(self, a: str, b: str) -> bool:
        """Neither precedes the other - parallel concepts, no shared dependence
        in either direction (each has groundwork the other does not need)."""
        return not self.precedes(a, b) and not self.precedes(b, a)

    # --- structure of the order -----------------------------------------
    def roots(self) -> list[str]:
        """Units with no prerequisites - where the subject can start."""
        return sorted(uid for uid, u in self.units.items() if not u.requires)

    def leaves(self) -> list[str]:
        """Units nothing else requires - the furthest tips of the subject."""
        required = {r for u in self.units.values() for r in u.requires}
        return sorted(uid for uid in self.units if uid not in required)

    def depth(self, unit_id: str) -> int:
        """Where `unit_id` sits on the prerequisite **depth scale**: the length of
        the longest chain of prerequisites beneath it. A root is depth 0; a unit
        resting only on roots is depth 1; and so on. This is the *height* of its
        foundation - how many layers deep it goes - as distinct from the *size* of
        its closure (the total groundwork). It places the **idea** on the scale,
        never a person; descriptive, never a gate."""
        if unit_id not in self.units:
            raise KeyError(f"unknown concept unit: {unit_id!r}")
        rank: dict[str, int] = {}
        for uid in self.learning_order([unit_id]):     # prerequisites before dependants
            reqs = self.units[uid].requires
            rank[uid] = 1 + max((rank[r] for r in reqs), default=-1)
        return rank[unit_id]

    def ranked(self) -> list[tuple[str, int]]:
        """Every unit with its depth, ascending - the whole depth scale, from the
        roots (where the subject starts) out to its deepest tips. Ties broken by
        id, so the scale is deterministic."""
        rank: dict[str, int] = {}
        for uid in self.learning_order(list(self.units)):
            reqs = self.units[uid].requires
            rank[uid] = 1 + max((rank[r] for r in reqs), default=-1)
        return sorted(rank.items(), key=lambda kv: (kv[1], kv[0]))

    def frontier(self) -> list[tuple[str, int]]:
        """The tips of the mapped subject: leaf units (nothing requires them) with
        their depth, deepest first. The **edge of the prerequisite lattice** - where
        the authored map currently ends. Complements `ranked` (the whole scale) by
        isolating its outer rim. Descriptive, never a gate."""
        return sorted(
            ((uid, self.depth(uid)) for uid in self.leaves()),
            key=lambda kv: (-kv[1], kv[0]),
        )

    def learning_order(self, unit_ids) -> list[str]:
        """A topological order of the closure of `unit_ids` (Kahn; ids break
        ties, so the order is deterministic). Descriptive: one sound sequence to
        learn them in, not the only one, and never a gate."""
        wanted: set[str] = set()
        for uid in unit_ids:
            wanted |= self.closure(uid)
        indeg = {
            uid: sum(1 for r in self.units[uid].requires if r in wanted)
            for uid in wanted
        }
        dependants: dict[str, list[str]] = {uid: [] for uid in wanted}
        for uid in wanted:
            for r in self.units[uid].requires:
                if r in wanted:
                    dependants[r].append(uid)
        ready = sorted(uid for uid, d in indeg.items() if d == 0)
        order: list[str] = []
        while ready:
            cur = ready.pop(0)
            order.append(cur)
            newly: list[str] = []
            for nxt in dependants[cur]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    newly.append(nxt)
            if newly:
                ready = sorted(ready + newly)
        return order


def from_mapping(raw: dict) -> ConceptAlgebra:
    """Build an algebra from a `{units, domain, title}` mapping, validating first.

    Raises ValueError (listing every problem) if the map is not a sound DAG, so a
    malformed prerequisite order can never quietly produce confident answers.
    """
    issues = validate_units(raw)
    if issues:
        raise ValueError("malformed concept-unit map: " + "; ".join(issues))
    units = {
        u["id"]: ConceptUnit(
            id=u["id"],
            name=u.get("name", u["id"]),
            requires=tuple(u.get("requires", ())),
            note=u.get("note", ""),
        )
        for u in raw.get("units", [])
    }
    return ConceptAlgebra(
        units=units,
        domain=raw.get("domain", ""),
        title=raw.get("title", ""),
    )


def load_units(path) -> ConceptAlgebra:
    """Load an authored concept-unit map (JSON) into a ConceptAlgebra."""
    import json
    from pathlib import Path

    return from_mapping(json.loads(Path(path).read_text(encoding="utf-8")))
