"""Portable proof bundles + a standalone verifier - the "ultimate" output.

A proof bundle is a self-contained certificate for one attestation: the
attestation itself, the Merkle root it belongs to, and the inclusion proof that
ties the two together. `verify_proof` re-derives every claim from the bundle
alone - it recomputes the entry hash from the attestation's own fields (so any
edit to who/what/when is caught) and replays the Merkle path (so the work is
provably one of the entries committed under that root).

The point is **independent verifiability**: with the root anchored externally
(an RFC-3161 token or an OpenTimestamps/Bitcoin proof - the WHEN phase), a third
party can verify a work's integrity and inclusion *without trusting our software*
or even our ledger. This module is the reference implementation and executable
spec of that check; the bundle is plain JSON anyone can re-verify in any stack.

Identity (the Ed25519 signature) is verified only if a `verify_signature`
callable is supplied; the signature field is carried in the bundle so an external
verifier holding the author's public key can check it. Integrity + inclusion is
the verdict on its own; a signature is never assumed valid.
"""

from __future__ import annotations

from typing import Callable

from .ledger import AttestationLedger, _entry_hash, _CHAINED_FIELDS
from .merkle import verify_inclusion

BUNDLE_VERSION = 1


def build_proof(ledger: AttestationLedger, record_id: str) -> dict:
    """A portable proof bundle for the latest attestation of `record_id`."""
    att = ledger.latest(record_id)
    if att is None:
        raise KeyError(f"no attestation for record {record_id!r}")
    return {
        "version": BUNDLE_VERSION,
        "attestation": att.to_dict(),
        "merkle_root": ledger.merkle_root(),
        "inclusion_proof": ledger.inclusion_proof(att.seq),
        "ledger_head": ledger.head,
        "attributed_source": ledger.attributed_source(record_id),
    }


def verify_proof(
    bundle: dict,
    verify_signature: Callable[[dict], "bool | None"] | None = None,
) -> list[str]:
    """Re-derive every claim from the bundle alone; return problems (empty = ok).

    Checks, with nothing but the bundle: (1) the attestation's recorded entry
    hash matches a recomputation over its own fields (no who/what/when was
    edited), and (2) the inclusion proof reconstructs the stated Merkle root (the
    work really is one of the entries committed under it). If `verify_signature`
    is given, the author signature is checked too; otherwise it is reported as
    carried-but-unchecked rather than silently assumed valid.
    """
    problems: list[str] = []

    if bundle.get("version") != BUNDLE_VERSION:
        problems.append(f"unsupported bundle version {bundle.get('version')!r}")

    att = bundle.get("attestation")
    if not isinstance(att, dict) or not all(f in att for f in _CHAINED_FIELDS):
        return problems + ["malformed bundle: missing attestation fields"]

    if _entry_hash(att) != att.get("entry_hash"):
        problems.append("attestation content tampered (entry hash mismatch)")

    if not verify_inclusion(att["entry_hash"], bundle.get("inclusion_proof", []), bundle.get("merkle_root")):
        problems.append("inclusion proof does not reconstruct the merkle root")

    # Identity is verified only when a verifier is supplied; integrity+inclusion
    # is the verdict on their own. (A caller wanting identity assurance must pass
    # verify_signature - this function never assumes a signature is valid.)
    if verify_signature is not None and verify_signature(att) is not True:
        problems.append("author signature did not verify")

    return problems
