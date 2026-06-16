"""Lineage tracing: follow the thread of conclusions through a record.

`attribute` says where one artifact came from; this walks the whole thread. For a
record it returns its **ancestors** (the prior pieces it transitively rests on -
the conclusions it was built from) and its **descendants** (everything that
transitively builds on it). That is the "correct thread of conclusions" made
navigable: you can see, for any piece, the chain it stands on and the chain that
stands on it. Pure standard library.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .ledger import Ledger, NON_WORK_KINDS


@dataclass
class LineageTrace:
    record_id: str
    parents: list[str] = field(default_factory=list)       # direct
    children: list[str] = field(default_factory=list)      # direct
    ancestors: list[str] = field(default_factory=list)     # transitive parents
    descendants: list[str] = field(default_factory=list)   # transitive children

    @property
    def is_origin(self) -> bool:
        return not self.ancestors

    @property
    def is_leaf(self) -> bool:
        return not self.descendants

    @property
    def summary(self) -> str:
        rests = "an origin (rests on nothing)" if self.is_origin else f"rests on {self.ancestors}"
        built = "a leaf (nothing builds on it)" if self.is_leaf else f"built on by {self.descendants}"
        return f"{self.record_id}:\n  {rests}\n  {built}"


def _maps(ledger: Ledger):
    works = [r for r in ledger.records if r.kind not in NON_WORK_KINDS]
    parents_of = {r.id: list(r.parents) for r in works}
    children_of: dict[str, list[str]] = {}
    for r in works:
        for p in r.parents:
            children_of.setdefault(p, []).append(r.id)
    return parents_of, children_of


def _reach(start: str, graph: dict[str, list[str]]) -> list[str]:
    seen: set[str] = set()
    stack = list(graph.get(start, []))
    while stack:
        node = stack.pop()
        if node not in seen:
            seen.add(node)
            stack.extend(graph.get(node, []))
    return sorted(seen)


def lineage_trace(ledger: Ledger, record_id: str) -> LineageTrace:
    """Trace a record's full thread: what it rests on, and what rests on it."""
    parents_of, children_of = _maps(ledger)
    if record_id not in parents_of:
        raise KeyError(f"no record '{record_id}' in the ledger")
    return LineageTrace(
        record_id=record_id,
        parents=list(parents_of[record_id]),
        children=sorted(children_of.get(record_id, [])),
        ancestors=_reach(record_id, parents_of),
        descendants=_reach(record_id, children_of),
    )
