"""Transcription journeys: an element snapshotted as it moves through the system.

An input does not arrive as its final form; it is transcribed - it enters, is
read, is turned into output, into code. Each step is a snapshot (see
`Imprinter.transcribe`), tagged with its information type and chained to the step
before it. This reads those snapshots back as a journey, so the path from entry to
final form - and the form at every step - is legible and tamper-evident.

`STAGES` is the example pipeline; any stage label is allowed. Pure standard library.
"""

from __future__ import annotations

from dataclasses import dataclass

from .ledger import Ledger

STAGES = ["entry", "input", "read", "output", "code"]


@dataclass
class JourneyStep:
    stage: str
    info_type: str
    record_id: str
    content_hash: str
    recorded_at: str


def elements(ledger: Ledger) -> list[str]:
    """Distinct elements that have a transcription journey, in first-seen order."""
    seen: list[str] = []
    for r in ledger.records:
        if r.element and r.element not in seen:
            seen.append(r.element)
    return seen


def journey(ledger: Ledger, element: str) -> list[JourneyStep]:
    """The ordered transcription steps recorded for `element`."""
    return [
        JourneyStep(
            stage=r.stage or "?",
            info_type=r.info_type or "unknown",
            record_id=r.id,
            content_hash=r.content_hash,
            recorded_at=r.recorded_at,
        )
        for r in ledger.records
        if r.element == element
    ]


def journey_summary(ledger: Ledger, element: str) -> str:
    """A one-line view of an element's path, e.g. entry(image) -> read(text) -> code(code)."""
    steps = journey(ledger, element)
    if not steps:
        return f"no transcription recorded for '{element}'"
    path = " -> ".join(f"{s.stage}({s.info_type})" for s in steps)
    return f"{element}: {path}"


@dataclass
class JourneyCheck:
    element: str
    stages: list[str]            # the actual stage sequence
    in_order: bool               # no step went backwards in the pipeline
    skipped: list[str]           # expected stages passed over between first and last
    out_of_order: list[str]      # steps that went backwards
    unknown: list[str]           # stages not in the pipeline at all

    @property
    def ok(self) -> bool:
        return self.in_order and not self.skipped

    @property
    def summary(self) -> str:
        if not self.stages:
            return f"{self.element}: no transcription recorded"
        bits = []
        if self.ok and not self.unknown:
            bits.append("follows the pipeline cleanly")
        if self.out_of_order:
            bits.append(f"out of order: {self.out_of_order}")
        if self.skipped:
            bits.append(f"skipped: {self.skipped}")
        if self.unknown:
            bits.append(f"off-pipeline stages: {self.unknown}")
        return f"{self.element} [{' -> '.join(self.stages)}]: " + "; ".join(bits)


def check_journey(ledger: Ledger, element: str, pipeline: list[str] | None = None) -> JourneyCheck:
    """Compare an element's actual journey to the expected stage pipeline.

    Descriptive, never a gate: a skipped or out-of-order stage may be perfectly
    legitimate. It reports the shape of the path so a human can judge it.
    """
    pipeline = pipeline or STAGES
    rank = {st: i for i, st in enumerate(pipeline)}
    stages = [s.stage for s in journey(ledger, element)]

    unknown = [st for st in stages if st not in rank]
    out_of_order: list[str] = []
    high = -1
    for st in stages:
        if st in rank:
            if rank[st] < high:
                out_of_order.append(st)
            else:
                high = rank[st]

    visited = [rank[st] for st in stages if st in rank]
    skipped: list[str] = []
    if visited:
        present = set(visited)
        skipped = [pipeline[i] for i in range(min(visited), max(visited) + 1) if i not in present]

    return JourneyCheck(
        element=element,
        stages=stages,
        in_order=not out_of_order,
        skipped=skipped,
        out_of_order=out_of_order,
        unknown=unknown,
    )
