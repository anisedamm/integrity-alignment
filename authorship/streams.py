"""Two parallel streams of thought: human input vs. the mirror's expansion.

Every work was produced by a `source` - the human author, or the mirror (an AI),
or the two in collaboration. Read across the whole record, those sources form two
streams running in parallel: what the human put in, and what the mirror expanded.
This describes them, and gauges how *aligned in parallel* they are.

The alignment that matters is structural and already attested: a mirror's
expansion should **reflect** human input - it should be grounded in it via lineage
(`parents`). So of the model-involved stream (mirror + collaboration), this reports
how much is **grounded** in the human stream (has a human ancestor) versus
**untethered** (mirror thought with no human origin). High parallelism means the
two streams run together - the mirror reflecting the author; low means the mirror
has drifted off on its own. Descriptive, never a gate. Pure standard library.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .fingerprint import fingerprint, jaccard
from .ledger import Ledger, NON_WORK_KINDS
from .provenance import (
    SOURCE_AUTHOR,
    SOURCE_COLLABORATION,
    SOURCE_EXTERNAL,
    SOURCE_MIRROR,
)
from .recognise import RECOGNITION_THRESHOLD


@dataclass
class StreamView:
    human: list[str] = field(default_factory=list)
    mirror: list[str] = field(default_factory=list)
    collaboration: list[str] = field(default_factory=list)
    external: list[str] = field(default_factory=list)
    grounded: list[str] = field(default_factory=list)     # model-involved, reflects human input
    untethered: list[str] = field(default_factory=list)   # model-involved, no human ancestor

    @property
    def parallelism(self) -> float:
        """Of the model-involved stream, the share grounded in the human stream."""
        involved = len(self.grounded) + len(self.untethered)
        if involved == 0:
            return 1.0   # no mirror stream yet -> nothing has drifted
        return round(len(self.grounded) / involved, 4)

    @property
    def summary(self) -> str:
        line = (
            f"streams: human x{len(self.human)}, mirror x{len(self.mirror)}, "
            f"collaboration x{len(self.collaboration)}, external x{len(self.external)}"
            f"  |  parallelism {self.parallelism:.2f}"
        )
        if self.untethered:
            line += f"; untethered mirror thought: {self.untethered}"
        return line


def stream_view(ledger: Ledger) -> StreamView:
    """Partition the record into human/mirror streams and gauge their parallelism."""
    works = [r for r in ledger.records if r.kind not in NON_WORK_KINDS]
    human_ids = {r.id for r in works if r.source == SOURCE_AUTHOR}
    parents_of = {r.id: list(r.parents) for r in works}

    def has_human_ancestor(rid: str, seen: set[str]) -> bool:
        for p in parents_of.get(rid, []):
            if p in human_ids:
                return True
            if p not in seen:
                seen.add(p)
                if has_human_ancestor(p, seen):
                    return True
        return False

    view = StreamView()
    for r in works:
        if r.source == SOURCE_AUTHOR:
            view.human.append(r.id)
        elif r.source == SOURCE_MIRROR:
            view.mirror.append(r.id)
        elif r.source == SOURCE_COLLABORATION:
            view.collaboration.append(r.id)
        elif r.source == SOURCE_EXTERNAL:
            view.external.append(r.id)
        # model-involved streams are graded on whether they reflect human input
        if r.source in (SOURCE_MIRROR, SOURCE_COLLABORATION):
            if has_human_ancestor(r.id, set()):
                view.grounded.append(r.id)
            else:
                view.untethered.append(r.id)
    return view


@dataclass
class StreamGauge:
    """Where an input sits relative to the human and mirror streams."""

    human_purpose: float       # newness vs the human stream (1 - best similarity)
    human_present: bool        # already recognised in the human stream
    human_corroborators: int
    mirror_purpose: float      # newness vs the mirror stream
    mirror_present: bool       # already recognised in the mirror stream
    mirror_corroborators: int

    @property
    def verdict(self) -> str:
        if not self.human_present and not self.mirror_present:
            return "new to both streams"
        if self.human_present and not self.mirror_present:
            return "already in the human stream; new to the mirror"
        if self.mirror_present and not self.human_present:
            return "already in the mirror stream; new to the human (the mirror reached it first)"
        return "present in both streams"

    @property
    def summary(self) -> str:
        return (
            f"placement: {self.verdict}\n"
            f"  vs human:  purpose {self.human_purpose:.2f}, "
            f"{self.human_corroborators} corroborator(s)\n"
            f"  vs mirror: purpose {self.mirror_purpose:.2f}, "
            f"{self.mirror_corroborators} corroborator(s)"
        )


def _measure_against(records: list, fp, recognition_threshold: float):
    best = 0.0
    authors: set[str] = set()
    for r in records:
        exact = fp.content_hash == r.content_hash or fp.normalized_hash == r.normalized_hash
        sim = 1.0 if exact else jaccard(tuple(fp.signature), tuple(r.signature))
        best = max(best, sim)
        if exact or sim >= recognition_threshold:
            authors.add(r.author)
    return best, authors


def locate_in_streams(
    text: str,
    ledger: Ledger,
    *,
    recognition_threshold: float = RECOGNITION_THRESHOLD,
) -> StreamGauge:
    """Locate `text` relative to the human and mirror streams separately."""
    fp = fingerprint(text)
    works = [r for r in ledger.records if r.kind not in NON_WORK_KINDS]
    human = [r for r in works if r.source == SOURCE_AUTHOR]
    mirror = [r for r in works if r.source in (SOURCE_MIRROR, SOURCE_COLLABORATION)]

    hb, ha = _measure_against(human, fp, recognition_threshold)
    mb, ma = _measure_against(mirror, fp, recognition_threshold)
    return StreamGauge(
        human_purpose=round(1.0 - hb, 4),
        human_present=hb >= recognition_threshold,
        human_corroborators=len(ha),
        mirror_purpose=round(1.0 - mb, 4),
        mirror_present=mb >= recognition_threshold,
        mirror_corroborators=len(ma),
    )
