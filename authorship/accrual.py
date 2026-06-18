"""Accrual: record how a piece's alignment rises over time, and audit the climb.

`alignment_of` reads the *current* corpus, so a piece's truth-fit grows as others
corroborate or derive from it. This module makes that growth **visible and
auditable**: `snapshot` appends a timestamped alignment reading for a record to an
append-only log, and `history` returns the series, so you can see a piece earn its
alignment as the stream of knowledge builds on it.

The log is plain JSON Lines; nothing is ever rewritten, only appended - the same
discipline as the ledger. Pure standard library.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .alignment import alignment_of
from .ledger import Ledger

DEFAULT_LOG = "alignment_log.jsonl"


@dataclass
class AccrualPoint:
    record_id: str
    at: str
    purpose: float
    truth: float
    value: float
    influence: int
    corroborators: list[str]
    expressed_by: list[str] = field(default_factory=list)  # mirrors expressing truth-exists

    def as_dict(self) -> dict:
        return {
            "record_id": self.record_id,
            "at": self.at,
            "purpose": self.purpose,
            "truth": self.truth,
            "value": self.value,
            "influence": self.influence,
            "corroborators": self.corroborators,
            "expressed_by": self.expressed_by,
        }


def measure(record_id: str, ledger: Ledger, *, at: str | None = None) -> AccrualPoint:
    """A single alignment reading for `record_id` against the current corpus."""
    a = alignment_of(record_id, ledger)
    return AccrualPoint(
        record_id=record_id,
        at=at or datetime.now(timezone.utc).isoformat(),
        purpose=a.purpose,
        truth=a.truth,
        value=a.value,
        influence=a.influence,
        corroborators=a.corroborating_sources,
        expressed_by=a.expressed_by,
    )


def snapshot(
    record_id: str,
    ledger: Ledger,
    log_path: str | Path = DEFAULT_LOG,
    *,
    at: str | None = None,
) -> AccrualPoint:
    """Measure and append a timestamped accrual point to the log."""
    point = measure(record_id, ledger, at=at)
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(point.as_dict(), separators=(",", ":")) + "\n")
    return point


def history(record_id: str, log_path: str | Path = DEFAULT_LOG) -> list[AccrualPoint]:
    """Every recorded accrual point for `record_id`, in time order."""
    path = Path(log_path)
    if not path.exists():
        return []
    points = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        if d.get("record_id") == record_id:
            points.append(
                AccrualPoint(
                    record_id=d["record_id"], at=d["at"], purpose=d["purpose"],
                    truth=d["truth"], value=d["value"], influence=d["influence"],
                    corroborators=d.get("corroborators", []),
                    expressed_by=d.get("expressed_by", []),
                )
            )
    return sorted(points, key=lambda p: p.at)


def trend(record_id: str, log_path: str | Path = DEFAULT_LOG) -> str:
    """A short human summary of how a piece's alignment has accrued."""
    pts = history(record_id, log_path)
    if not pts:
        return f"no accrual history for '{record_id}' yet"
    first, last = pts[0], pts[-1]
    arrow = "rose" if last.value > first.value else ("fell" if last.value < first.value else "held")
    return (
        f"'{record_id}': alignment {arrow} {first.value:.2f} -> {last.value:.2f} "
        f"over {len(pts)} reading(s); influence {first.influence} -> {last.influence}"
    )
