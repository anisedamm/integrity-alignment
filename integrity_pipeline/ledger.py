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

Two roles are recorded, never conflated:
  - `originator` - the human SOURCE of the original knowledge (the protectable
    contribution).
  - `constructor` - the agent that BUILT the work from it (e.g. an AI assistant).
    This is a provenance fact ("who built it"), NOT a claim of ownership; an AI
    cannot own or author IP, so a construction is recorded as machine-built while
    its originator (source) flows through and remains the locus of protection.
A `construction` carries `derived_from` lineage back to the `concept` it was
built from, so every built artifact reflects back to its human source.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict, replace
from pathlib import Path

from .canonical import content_digest, raw_digest
from .merkle import merkle_root as _merkle_root, inclusion_proof as _inclusion_proof

GENESIS = "genesis:0"
_CHAINED_FIELDS = (
    "seq",
    "record_id",
    "kind",
    "raw_digest",
    "originator",
    "constructor",
    "derived_from",
    "role",
    "created_on",
    "signature",
    "prev_hash",
)


@dataclass(frozen=True)
class Attestation:
    seq: int
    record_id: str
    kind: str           # "concept" | "construction" | "contribution" | "attestation"
    raw_digest: str
    originator: str     # the human SOURCE of the original knowledge
    constructor: str    # the building agent (a provenance fact, NOT an owner)
    derived_from: list  # record_ids this was built from (lineage back to source)
    role: str           # for a contribution: the contributor's role (author/editor/...)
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
        kind: str = "attestation",
        constructor: str = "",
        derived_from=None,
        role: str = "",
        signature: str = "",
        signer=None,
    ) -> Attestation:
        """Append an attestation, linking it to the current head.

        `constructor` defaults to the originator (self-built); `derived_from`
        records the record_ids a construction was built from. If `signer` (a
        callable over the field dict) is given, it signs the bound fields and its
        result replaces `signature` - so the signature covers exactly the stored
        who/what/when.
        """
        fields = {
            "seq": len(self._entries),
            "record_id": record_id,
            "kind": kind,
            "raw_digest": raw_digest,
            "originator": originator,
            "constructor": constructor or originator,
            "derived_from": list(derived_from or []),
            "role": role,
            "created_on": created_on,
            "prev_hash": self.head,
        }
        fields["signature"] = signer(fields) if signer is not None else signature
        att = Attestation(**fields, entry_hash=_entry_hash(fields))
        self._entries.append(att)
        return att

    def attest(self, content, *, record_id: str, originator: str, created_on: str, signature: str = "") -> Attestation:
        """Append a generic attestation computing the exact-content digest."""
        return self.append(
            record_id=record_id, raw_digest=raw_digest(content),
            originator=originator, created_on=created_on, signature=signature,
        )

    def attest_concept(
        self, content, *, record_id: str, originator: str, created_on: str, signature: str = "", signer=None
    ) -> Attestation:
        """Attest ORIGINAL KNOWLEDGE: the originator is its source (and builder)."""
        return self.append(
            record_id=record_id, raw_digest=raw_digest(content), kind="concept",
            originator=originator, constructor=originator,
            created_on=created_on, signature=signature, signer=signer,
        )

    def attest_construction(
        self,
        content,
        *,
        record_id: str,
        originator: str,
        constructor: str,
        derived_from,
        created_on: str,
        signature: str = "",
        signer=None,
    ) -> Attestation:
        """Attest a CONSTRUCTION (e.g. code) built by `constructor` from the
        originator's concept(s). The originator (source) flows through; the
        constructor is the building agent, recorded as provenance - never owner."""
        return self.append(
            record_id=record_id, raw_digest=raw_digest(content), kind="construction",
            originator=originator, constructor=constructor, derived_from=derived_from,
            created_on=created_on, signature=signature, signer=signer,
        )

    def attest_contribution(
        self,
        content,
        *,
        record_id: str,
        work_id: str,
        contributor: str,
        role: str,
        created_on: str,
        signature: str = "",
        signer=None,
    ) -> Attestation:
        """Attest one CONTRIBUTOR's claimed contribution to a shared `work_id`.

        Each contributor's claim is its own chained, tamper-evident entry
        (kind="contribution", originator = the contributor, role = their role),
        linked to the work - so joint authorship is provable and a contribution
        dispute has an ordered, signed record.
        """
        return self.append(
            record_id=record_id, raw_digest=raw_digest(content), kind="contribution",
            originator=contributor, constructor=contributor, derived_from=[work_id],
            role=role, created_on=created_on, signature=signature, signer=signer,
        )

    def contributions_to(self, work_id: str) -> list[Attestation]:
        """All contribution attestations naming `work_id`, in ledger order."""
        return [e for e in self._entries if e.kind == "contribution" and work_id in e.derived_from]

    def all(self) -> list[Attestation]:
        return list(self._entries)

    def for_record(self, record_id: str) -> list[Attestation]:
        return [e for e in self._entries if e.record_id == record_id]

    def latest(self, record_id: str) -> Attestation | None:
        records = self.for_record(record_id)
        return records[-1] if records else None

    def concept_roots(self, record_id: str) -> list[Attestation]:
        """The concept attestation(s) a work ultimately traces back to.

        Walks `derived_from` lineage to its concept roots - the human-originated
        sources a construction reflects back to (the mirror).
        """
        seen: set[str] = set()
        roots: list[Attestation] = []
        stack = [record_id]
        while stack:
            rid = stack.pop()
            if rid in seen:
                continue
            seen.add(rid)
            att = self.latest(rid)
            if att is None:
                continue
            if att.kind == "concept":
                roots.append(att)
            stack.extend(att.derived_from)
        return roots

    def attributed_source(self, record_id: str) -> str | None:
        """The originator a work traces back to - its source - if unambiguous."""
        originators = {r.originator for r in self.concept_roots(record_id)}
        return originators.pop() if len(originators) == 1 else None

    def __len__(self) -> int:
        return len(self._entries)

    def __iter__(self):
        return iter(self._entries)

    # --- Merkle aggregation (one anchor proves all entries) ---------------

    def merkle_root(self) -> str:
        """The Merkle root over all entry hashes - the single value to anchor."""
        return _merkle_root([e.entry_hash for e in self._entries])

    def inclusion_proof(self, seq: int) -> list[dict]:
        """The audit path proving entry `seq` is in the tree under merkle_root()."""
        return _inclusion_proof([e.entry_hash for e in self._entries], seq)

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
