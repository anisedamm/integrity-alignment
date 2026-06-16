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
