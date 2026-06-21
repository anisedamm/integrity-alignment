"""Interop: express the identity as a DID, and its attestations as credentials.

The framework already mints an identifier, binds keys to it, and signs attestations
with Ed25519. This module speaks those in the **W3C decentralized-identity** vocabulary
so the backing is usable by standard tooling, not only by this package:

  * **`did:key`** - a self-certifying identifier derived from an Ed25519 public key.
    The key *is* in the identifier (multicodec `ed25519-pub` + base58btc), so a
    `did:key` credential can be verified from the DID alone, no registry to trust.
  * **DID Document** - the identity's keys laid out as verification methods: the
    Ed25519 method in full, the git (ssh/gpg) keys linked by fingerprint.
  * **Verifiable Credential** - any claim (the identity binding, a delegation, a
    session attestation) wrapped as a VC and signed; `verify_credential` checks the
    proof against the issuer DID.

Honest about the gap, the same as everywhere here:

  * The proof is Ed25519 over **canonical JSON** (sorted keys). Standards-strict VCs
    canonicalize with JCS or JSON-LD URDNA2015; we do not pull in that machinery, so
    a credential issued here verifies *here and by any verifier using the same
    canonicalization*, and the doc says so plainly rather than implying full LD
    interop.
  * Keyless signing (Sigstore / OIDC short-lived certs) is the natural cloud-stream
    issuer, but it needs network + an identity provider - left as a documented,
    **dormant** hook (`interop-flow.md`), never faked offline.

Pure standard library; signatures reuse `signing.py` (vendored Ed25519).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from .signing import verify_signature

if TYPE_CHECKING:  # avoid a runtime import cycle; we only need the shape
    from .identity import Identity

# base58btc (Bitcoin alphabet) - the encoding did:key and multibase 'z' use.
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
# multicodec varint prefix for an Ed25519 public key.
_ED25519_MULTICODEC = b"\xed\x01"
_MULTIBASE_B58 = "z"


def b58encode(data: bytes) -> str:
    n = int.from_bytes(data, "big")
    out = ""
    while n > 0:
        n, r = divmod(n, 58)
        out = _B58[r] + out
    pad = len(data) - len(data.lstrip(b"\x00"))
    return "1" * pad + out


def b58decode(s: str) -> bytes:
    n = 0
    for ch in s:
        n = n * 58 + _B58.index(ch)
    body = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    pad = len(s) - len(s.lstrip("1"))
    return b"\x00" * pad + body


def _multibase_ed25519(public_key_hex: str) -> str:
    return _MULTIBASE_B58 + b58encode(_ED25519_MULTICODEC + bytes.fromhex(public_key_hex))


def did_key(public_key_hex: str) -> str:
    """The `did:key` for an Ed25519 public key - self-certifying, no registry."""
    return "did:key:" + _multibase_ed25519(public_key_hex)


def did_key_to_public(did: str) -> str:
    """Recover the Ed25519 public key (hex) from a `did:key`. The DID carries the key."""
    if not did.startswith("did:key:z"):
        raise ValueError("not an ed25519 did:key")
    data = b58decode(did[len("did:key:z"):])
    if data[:2] != _ED25519_MULTICODEC:
        raise ValueError("did:key is not an ed25519 key")
    return data[2:].hex()


def _vm_id(did: str) -> str:
    return f"{did}#{did.split(':')[-1]}"


def did_document(identity: "Identity", public_key_hex: str) -> dict:
    """Render an identity as a DID Document keyed by its Ed25519 (authorship) key.

    The Ed25519 key is a full `Ed25519VerificationKey2020`; the git keys (ssh/gpg)
    are linked as references by fingerprint - honestly, since the binding stores their
    fingerprint, not their full public key.
    """
    did = did_key(public_key_hex)
    vm = _vm_id(did)
    methods = [{
        "id": vm,
        "type": "Ed25519VerificationKey2020",
        "controller": did,
        "publicKeyMultibase": _multibase_ed25519(public_key_hex),
    }]
    for k in identity.keys:
        methods.append({
            "id": f"{did}#{k.fmt}:{k.fingerprint}",
            "type": f"{k.fmt.upper()}VerificationKeyFingerprint2020",
            "controller": did,
            "fingerprint": k.fingerprint,   # a fingerprint, not the full key (honest)
            "stream": k.stream,
            "role": k.role,
        })
    return {
        "@context": ["https://www.w3.org/ns/did/v1"],
        "id": did,
        "alsoKnownAs": list(identity.accounts),
        "verificationMethod": methods,
        "authentication": [vm],
        "assertionMethod": [vm],
    }


def _canonical(credential: dict) -> str:
    """Canonical bytes the proof signs: the credential minus its `proof`."""
    payload = {k: v for k, v in credential.items() if k != "proof"}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def issue_credential(
    subject: dict,
    *,
    signer,
    credential_type: str,
    issuer_did: str | None = None,
    issued_at: str | None = None,
) -> dict:
    """Wrap `subject` as a Verifiable Credential signed by `signer` (an Ed25519 key).

    The issuer defaults to the signer's own `did:key`, making the credential
    self-certifying: a verifier needs only the credential.
    """
    issuer = issuer_did or did_key(signer.public_key_hex)
    when = issued_at or datetime.now(timezone.utc).isoformat()
    vc = {
        "@context": ["https://www.w3.org/2018/credentials/v1"],
        "type": ["VerifiableCredential", credential_type],
        "issuer": issuer,
        "issuanceDate": when,
        "credentialSubject": subject,
    }
    vc["proof"] = {
        "type": "Ed25519Signature2020",
        "created": when,
        "verificationMethod": _vm_id(issuer) if issuer.startswith("did:key:") else issuer,
        "proofPurpose": "assertionMethod",
        "proofValue": signer.sign(_canonical(vc)),
    }
    return vc


def verify_credential(vc: dict, *, public_key_hex: str | None = None) -> tuple[bool, str]:
    """Verify a credential's proof. If the issuer is a `did:key`, the key is taken
    from the DID itself (self-certifying); otherwise pass `public_key_hex`."""
    issuer = vc.get("issuer")
    proof = vc.get("proof") or {}
    sig = proof.get("proofValue")
    pub = public_key_hex
    if pub is None and isinstance(issuer, str) and issuer.startswith("did:key:z"):
        try:
            pub = did_key_to_public(issuer)
        except ValueError:
            return (False, "issuer did:key is malformed")
    if not pub or not sig:
        return (False, "missing issuer key or proof value")
    if verify_signature(pub, sig, _canonical(vc)):
        return (True, f"credential verified against {issuer}")
    return (False, "credential proof does not verify")
