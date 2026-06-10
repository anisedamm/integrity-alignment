"""The append-only attestation ledger - the UNCHANGED pillar of authorship.

Each attestation commits to the hash of the previous one (`prev_hash`), so the
past cannot be edited or reordered without breaking every hash after it - a
tamper-evident, ordered log. This is deliberately *separate* from the mutable
gate-verdict state (`ProvenanceStore`): a verdict is a current view that changes
as trust changes, whereas an attestation ("X claimed authorship of content H at
T, signed S") is a historical fact that must never be rewritten.

An entry binds the **exact-content** digest (`raw_digest`), the `originator`, and
the claimed `created_on` together with the chain link, so none of those can be
altered after the fact without detection. The `signature` is whatever the author
produced (HMAC today, Ed25519 once available) - the ledger stores and chains it;
it does not verify identity itself.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict, replace
from pathlib import Path

from .canonical import content_digest, raw_digest

GENESIS = "genesis:0"
_CHAINED_FIELDS = (
    "seq",
    "record_id",
    "raw_digest",
    "originator",
    "created_on",
    "signature",
    "prev_hash",
)


@dataclass(frozen=True)
class Attestation:
    seq: int
    record_id: str
    raw_digest: str
    originator: str
    created_on: str
    signature: str
    prev_hash: str
    entry_hash: str

    def to_dict(self) -> dict:
        return asdict(self)


def _entry_hash(fields: dict) -> str:
    """A domain-separated hash over the chained fields (excludes entry_hash)."""
    return content_digest({k: fields[k] for k in _CHAINED_FIELDS})


class AttestationLedger:
    """An append-only, hash-chained log of authorship attestations."""

    def __init__(self) -> None:
        self._entries: list[Attestation] = []

    @property
    def head(self) -> str:
        return self._entries[-1].entry_hash if self._entries else GENESIS

    def append(
        self,
        *,
        record_id: str,
        raw_digest: str,
        originator: str,
        created_on: str,
        signature: str = "",
    ) -> Attestation:
        """Append an attestation, linking it to the current head."""
        fields = {
            "seq": len(self._entries),
            "record_id": record_id,
            "raw_digest": raw_digest,
            "originator": originator,
            "created_on": created_on,
            "signature": signature,
            "prev_hash": self.head,
        }
        att = Attestation(**fields, entry_hash=_entry_hash(fields))
        self._entries.append(att)
        return att

    def attest(self, content, *, record_id: str, originator: str, created_on: str, signature: str = "") -> Attestation:
        """Append an attestation computing the exact-content digest from `content`."""
        return self.append(
            record_id=record_id,
            raw_digest=raw_digest(content),
            originator=originator,
            created_on=created_on,
            signature=signature,
        )

    def all(self) -> list[Attestation]:
        return list(self._entries)

    def for_record(self, record_id: str) -> list[Attestation]:
        return [e for e in self._entries if e.record_id == record_id]

    def __len__(self) -> int:
        return len(self._entries)

    def __iter__(self):
        return iter(self._entries)

    def verify(self) -> list[str]:
        """Recompute the whole chain; return tamper findings (empty = intact).

        Detects an edited field (its recomputed hash no longer matches) and a
        broken/reordered link (an entry's prev_hash != the actual previous hash).
        """
        problems: list[str] = []
        prev = GENESIS
        for i, e in enumerate(self._entries):
            if e.seq != i:
                problems.append(f"entry {i}: out-of-order seq {e.seq}")
            if e.prev_hash != prev:
                problems.append(f"entry {i} ({e.record_id}): broken chain link")
            if _entry_hash(e.to_dict()) != e.entry_hash:
                problems.append(f"entry {i} ({e.record_id}): content tampered (hash mismatch)")
            prev = e.entry_hash
        return problems

    # --- persistence ------------------------------------------------------

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps([e.to_dict() for e in self._entries], indent=2))

    @classmethod
    def load(cls, path: str | Path) -> "AttestationLedger":
        led = cls()
        data = json.loads(Path(path).read_text()) if Path(path).exists() else []
        led._entries = [Attestation(**e) for e in data]
        return led
