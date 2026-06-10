"""Authorship workflow - the front door for the "this was mine first" stack.

Wraps the append-only ledger into one cohesive flow: register a **concept** (your
original knowledge - the source), record **constructions** built from it (by you
or an AI), prove any work with a portable bundle, verify, and emit a
human-readable **authorship manifest** fixed by a single Merkle root. Like
`run_pipeline`/`governance_sweep` elsewhere, it composes the pieces so a caller
does not assemble them by hand.

The manifest is the legal-evidence packaging: a plain-language, affidavit-style
record of every work, its source (originator), its builder (constructor), its
exact-content digest and date - all fixed by one Merkle root that can be
externally timestamped to establish the date for the whole corpus at once.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Callable

import json

from .canonical import raw_digest
from .ledger import AttestationLedger, Attestation
from .proof import build_proof, verify_proof
from .anchor import anchor_file, AnchorReport

MANIFEST_VERSION = 1


def _today() -> str:
    return date.today().isoformat()


class Authorship:
    """A cohesive front door over an append-only attestation ledger."""

    def __init__(self, ledger: AttestationLedger | None = None) -> None:
        self.ledger = ledger or AttestationLedger()

    @staticmethod
    def _signer(signing_key):
        if signing_key is None:
            return None
        from .signing import make_attestation_signer  # opt-in crypto, lazy import
        return make_attestation_signer(signing_key)

    # --- register --------------------------------------------------------

    def register_concept(
        self,
        content=None,
        *,
        record_id: str,
        originator: str,
        digest: str | None = None,
        created_on: str | None = None,
        signature: str = "",
        signing_key=None,
    ) -> Attestation:
        """Record ORIGINAL KNOWLEDGE - the originator is its source (and builder).

        Provide `content` (its exact-content hash is computed and recorded; the
        content itself is never stored in the ledger), or a pre-computed `digest`
        (so the content is never even seen by the system). The digest path is a
        private, dated **precedence record for an unpublished idea** - the "sealed
        envelope done right": commit the hash now, reveal the content later with
        `reveal_matches` to prove it is the one you committed.
        """
        if (content is None) == (digest is None):
            raise ValueError("provide exactly one of `content` or `digest`")
        signer = self._signer(signing_key)
        if content is not None:
            return self.ledger.attest_concept(
                content, record_id=record_id, originator=originator,
                created_on=created_on or _today(), signature=signature, signer=signer,
            )
        algo, _, hexpart = str(digest).partition(":")
        if not algo or not hexpart:
            raise ValueError(f"malformed digest {digest!r} (expected algo:hash)")
        return self.ledger.append(
            record_id=record_id, raw_digest=digest, kind="concept",
            originator=originator, constructor=originator,
            created_on=created_on or _today(), signature=signature, signer=signer,
        )

    def reveal_matches(self, record_id: str, content) -> bool:
        """True iff `content` is the one committed under `record_id`.

        The reveal check for a hash-committed concept: recomputes the exact-content
        digest and compares it to what was registered - proving the content you now
        disclose is precisely the one whose hash was dated in the ledger.
        """
        att = self.ledger.latest(record_id)
        return att is not None and att.raw_digest == raw_digest(content)

    def register_construction(
        self,
        content,
        *,
        record_id: str,
        originator: str,
        constructor: str,
        derived_from,
        created_on: str | None = None,
        signature: str = "",
        signing_key=None,
    ) -> Attestation:
        """Record a built work: `constructor` built it from the originator's
        concept(s). The originator (source) flows through; the constructor is a
        provenance fact, never an owner."""
        return self.ledger.attest_construction(
            content, record_id=record_id, originator=originator, constructor=constructor,
            derived_from=derived_from, created_on=created_on or _today(),
            signature=signature, signer=self._signer(signing_key),
        )

    def register_contribution(
        self,
        content,
        *,
        record_id: str,
        work_id: str,
        contributor: str,
        role: str,
        created_on: str | None = None,
        signature: str = "",
        signing_key=None,
    ) -> Attestation:
        """Record one CONTRIBUTOR's claimed contribution to a shared work.

        For co-authored works: each contributor's claim (their role + claimed
        contribution over the shared work) is its own chained, tamper-evident
        attestation, so joint authorship is provable.
        """
        return self.ledger.attest_contribution(
            content, record_id=record_id, work_id=work_id, contributor=contributor,
            role=role, created_on=created_on or _today(), signature=signature,
            signer=self._signer(signing_key),
        )

    def contributors(self, work_id: str) -> list[dict]:
        """The recorded contributors to `work_id` - who, what role, when."""
        return [
            {
                "contributor": c.originator,
                "role": c.role,
                "record_id": c.record_id,
                "content_digest": c.raw_digest,
                "created_on": c.created_on,
            }
            for c in self.ledger.contributions_to(work_id)
        ]

    # --- prove / verify --------------------------------------------------

    def prove(self, record_id: str) -> dict:
        """A portable proof bundle for `record_id`."""
        return build_proof(self.ledger, record_id)

    @staticmethod
    def verify(bundle: dict, verify_signature: Callable[[dict], "bool | None"] | None = None) -> list[str]:
        return verify_proof(bundle, verify_signature=verify_signature)

    def verify_ledger(self) -> list[str]:
        """Tamper check over the whole ledger (empty = intact)."""
        return self.ledger.verify()

    def source_of(self, record_id: str) -> str | None:
        """The originator a work traces back to - its source."""
        return self.ledger.attributed_source(record_id)

    # --- manifest (legal-evidence packaging) -----------------------------

    def manifest(self, *, generated_on: str | None = None) -> dict:
        """A machine-readable authorship manifest fixed by one Merkle root."""
        entries = [
            {
                "record_id": e.record_id,
                "kind": e.kind,
                "originator": e.originator,
                "constructor": e.constructor,
                "derived_from": e.derived_from,
                "role": e.role,
                "content_digest": e.raw_digest,
                "created_on": e.created_on,
                "source": self.ledger.attributed_source(e.record_id),
            }
            for e in self.ledger.all()
        ]
        return {
            "manifest_version": MANIFEST_VERSION,
            "generated_on": generated_on or _today(),
            "merkle_root": self.ledger.merkle_root(),
            "ledger_head": self.ledger.head,
            "tamper_check": self.ledger.verify(),  # [] = intact
            "entries": entries,
        }

    def manifest_text(self, *, generated_on: str | None = None) -> str:
        """A plain-language, affidavit-style rendering of the manifest."""
        m = self.manifest(generated_on=generated_on)
        intact = not m["tamper_check"]
        lines = [
            "AUTHORSHIP MANIFEST",
            f"Generated: {m['generated_on']}",
            f"Merkle root (fixes every entry below): {m['merkle_root']}",
            f"Ledger integrity: {'INTACT' if intact else 'TAMPERED: ' + str(m['tamper_check'])}",
            "",
            "The originator is the human source of the original knowledge (the",
            "protectable contribution). A 'construction' is recorded as built by the",
            "named agent - a provenance fact, not a claim of ownership. Each entry's",
            "exact content is fixed by its digest; the whole set is fixed by the Merkle",
            "root above, which can be externally timestamped to establish the date.",
            "",
        ]
        for i, e in enumerate(m["entries"], 1):
            if e["kind"] == "contribution":
                line = (
                    f"{i}. [contribution] {e['record_id']!r} - contributor: "
                    f"{e['originator']} ({e['role']}); to: "
                    f"{', '.join(map(str, e['derived_from']))}"
                )
                lines.append(line)
                lines.append(f"     content: {e['content_digest']}; date: {e['created_on']}")
                continue
            line = (
                f"{i}. [{e['kind']}] {e['record_id']!r} - source (originator): "
                f"{e['originator']}; built by: {e['constructor']}"
            )
            if e["derived_from"]:
                line += f"; derived from: {', '.join(map(str, e['derived_from']))}"
            lines.append(line)
            lines.append(f"     content: {e['content_digest']}; date: {e['created_on']}")
        return "\n".join(lines)

    # --- anchoring (the WHEN pillar, made automatic) ---------------------

    def anchor(
        self,
        manifest_path: str | Path = "authorship_manifest.json",
        *,
        message: str | None = None,
        repo_dir: str | None = None,
        sign: bool = False,
        opentimestamps: bool = True,
    ) -> AnchorReport:
        """Write the manifest and anchor it: git-commit + OpenTimestamps.

        One anchor over the manifest's single Merkle root fixes the whole corpus
        at a date. Best-effort and honest: steps that can't run (no git/`ots`/net)
        are reported as skipped, never silently assumed done. Call this at the end
        of a working session, or wire it to a git hook / CI to fire automatically.
        """
        m = self.manifest()
        Path(manifest_path).write_text(json.dumps(m, indent=2, sort_keys=True))
        msg = message or f"authorship anchor: merkle_root {m['merkle_root'][:16]}"
        return anchor_file(
            manifest_path, message=msg, repo_dir=repo_dir, sign=sign, opentimestamps=opentimestamps
        )

    # --- persistence ------------------------------------------------------

    def save(self, path: str | Path) -> None:
        self.ledger.save(path)

    @classmethod
    def load(cls, path: str | Path) -> "Authorship":
        return cls(AttestationLedger.load(path))
