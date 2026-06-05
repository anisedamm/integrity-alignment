"""Quarantine + adjudication - where non-admitted records go, never silently.

P1's UNVERIFIABLE/BLOCKED records are not dropped (which loses recoverable data)
and not passed (the false green). They land here with their disqualifying reasons
and enter a human adjudication queue. A pending item is resolved exactly one way,
and the resolution is recorded:

  - backfill: supply corrected/complete provenance and re-gate; on PASS it leaves
    the queue (optionally into the provenance store);
  - purge: drop the content, keeping a provenance stub for audit;
  - escalate: hand to a human/legal owner, still on the record.

This is the operational home of "absence of provenance is not innocence": the
unverifiable is held for a person to decide, not waved through and not forgotten.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .p1_provenance import (
    Verdict,
    RefStatus,
    ProvenanceResult,
    gate_provenance,
    default_verify_signature,
    default_resolve_ref,
)
from .provenance_store import ProvenanceStore

PENDING = "pending"
BACKFILLED = "backfilled"
PURGED = "purged"
ESCALATED = "escalated"


@dataclass
class QuarantinedRecord:
    key: str
    record_id: str | None
    block: dict
    verdict: Verdict
    reasons: list[str] = field(default_factory=list)
    status: str = PENDING


class Quarantine:
    """A holding area + adjudication queue for non-admitted records."""

    def __init__(self) -> None:
        self._items: dict[str, QuarantinedRecord] = {}
        self._counter = 0

    def add(self, block: dict, result: ProvenanceResult) -> str:
        """Quarantine a non-admitted record. Admitted records are rejected."""
        if result.verdict is Verdict.PASS:
            raise ValueError("admitted records do not belong in quarantine")
        rid = result.record_id if isinstance(result.record_id, str) and result.record_id else None
        if rid is not None:
            key = rid
        else:
            key = f"_anon-{self._counter}"
            self._counter += 1
        self._items[key] = QuarantinedRecord(
            key,
            rid,
            dict(block) if isinstance(block, dict) else {"_raw": repr(block)},
            result.verdict,
            list(result.reasons),
        )
        return key

    def get(self, key: str) -> QuarantinedRecord | None:
        return self._items.get(key)

    def pending(self) -> list[QuarantinedRecord]:
        return [i for i in self._items.values() if i.status == PENDING]

    def all(self) -> list[QuarantinedRecord]:
        return list(self._items.values())

    def __len__(self) -> int:
        return len(self._items)

    # --- adjudication outcomes -------------------------------------------

    def backfill(
        self,
        key: str,
        updated_block: dict,
        registry: dict[str, dict],
        *,
        verify_signature: Callable[[dict, dict], "bool | None"] = default_verify_signature,
        resolve_ref: Callable[[str], RefStatus] = default_resolve_ref,
        store: ProvenanceStore | None = None,
    ) -> ProvenanceResult:
        """Re-gate a corrected block. On PASS it leaves the queue (optionally
        into `store`); otherwise it stays pending with the fresh reasons."""
        item = self._items[key]
        result = gate_provenance(updated_block, registry, verify_signature, resolve_ref)
        item.block = dict(updated_block)
        item.verdict = result.verdict
        item.reasons = list(result.reasons)
        if result.verdict is Verdict.PASS:
            item.status = BACKFILLED
            if store is not None:
                store.add(updated_block, result)
        return result

    def purge(self, key: str) -> None:
        """Drop the content, keep a provenance stub for the audit trail."""
        item = self._items[key]
        item.status = PURGED
        item.block = {"record_id": item.record_id, "_purged": True}

    def escalate(self, key: str) -> None:
        self._items[key].status = ESCALATED

    # --- persistence ------------------------------------------------------

    def save(self, path: str | Path) -> None:
        data = {
            k: {
                "record_id": i.record_id,
                "block": i.block,
                "verdict": i.verdict.value,
                "reasons": i.reasons,
                "status": i.status,
            }
            for k, i in self._items.items()
        }
        Path(path).write_text(json.dumps(data, indent=2, sort_keys=True))

    @classmethod
    def load(cls, path: str | Path) -> "Quarantine":
        q = cls()
        data = json.loads(Path(path).read_text()) if Path(path).exists() else {}
        for k, i in data.items():
            q._items[k] = QuarantinedRecord(
                k, i["record_id"], i["block"], Verdict(i["verdict"]), list(i["reasons"]), i["status"]
            )
        return q
