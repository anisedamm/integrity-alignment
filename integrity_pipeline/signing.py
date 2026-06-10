"""Ed25519 authorship signing - the WHO pillar (non-repudiation).

The demo HMAC elsewhere proves *tamper-evidence* but not *authorship*: the
verifier holds the same secret, so anyone who can verify could also forge. This
module uses **asymmetric Ed25519**: you sign with a private key only you hold,
and anyone verifies with your public key - so only the key-holder could have
produced the signature.

The signature binds the authorship claim (`record_id`, `kind`, `raw_digest`,
`originator`, `constructor`, `derived_from`, `role`, `created_on`) over a
domain-separated canonical payload, so editing who/what/when invalidates it.
`make_attestation_signer` produces a signer to hand to the ledger; an
author-key registry + `make_author_verifier` produces the verifier to hand to
`verify_proof`.

This module is **opt-in**: it is the only part that imports `cryptography`, and
`import integrity_pipeline` does not import it - so the rest of the package works
even where the crypto backend is unavailable. `pip install cryptography`.
"""

from __future__ import annotations

from typing import Callable

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    PrivateFormat,
    PublicFormat,
    NoEncryption,
)

from .canonical import canonicalize

# Fields the authorship signature binds (everything semantic; not seq/prev/sig).
SIGNED_FIELDS = (
    "record_id",
    "kind",
    "raw_digest",
    "originator",
    "constructor",
    "derived_from",
    "role",
    "created_on",
)


def attestation_payload(att: dict) -> bytes:
    """The exact bytes an attestation's signature covers (domain-separated)."""
    return canonicalize({k: att.get(k) for k in SIGNED_FIELDS})


def generate_signing_key() -> Ed25519PrivateKey:
    return Ed25519PrivateKey.generate()


def public_key_hex(key) -> str:
    pub = key.public_key() if isinstance(key, Ed25519PrivateKey) else key
    return pub.public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def private_key_hex(key: Ed25519PrivateKey) -> str:
    return key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()).hex()


def load_private_key(hex_str: str) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(bytes.fromhex(hex_str))


def sign_bytes(private_key: Ed25519PrivateKey, message: bytes) -> str:
    return "ed25519:" + private_key.sign(message).hex()


def verify_bytes(public_key_hex: str, signature: str, message: bytes) -> bool:
    if not isinstance(signature, str) or not signature.startswith("ed25519:"):
        return False
    try:
        pub = Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key_hex))
        pub.verify(bytes.fromhex(signature.split(":", 1)[1]), message)
        return True
    except Exception:
        return False


def make_attestation_signer(private_key: Ed25519PrivateKey) -> Callable[[dict], str]:
    """A signer to pass to the ledger: signs an attestation's bound payload."""
    return lambda fields: sign_bytes(private_key, attestation_payload(fields))


def make_author_verifier(author_keys: dict[str, str]) -> Callable[[dict], bool]:
    """A verifier to pass to `verify_proof`: checks an attestation's signature
    against the originator's registered public key.

    Returns True only for a valid signature by the named originator's key. An
    unsigned attestation, an unknown originator, or a bad signature -> False (if
    you are verifying signatures, an unverifiable one does not pass).
    """
    def verify(att: dict) -> bool:
        sig = att.get("signature") or ""
        pub = author_keys.get(att.get("originator"))
        if not sig or pub is None:
            return False
        return verify_bytes(pub, sig, attestation_payload(att))

    return verify
