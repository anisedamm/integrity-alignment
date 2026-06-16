"""Signing: prove a record is *yours*, not merely present in the chain.

The hash chain proves a record exists and has not been altered; it does not, by
itself, say *who* wrote it. An Ed25519 signature closes that gap: each entry is
signed by your private key, and anyone can check it against your **published
public key**. Identity becomes provable - "this is mine" - to a third party.

Key handling, stated plainly because it is the whole security model:

  * The **private key** is your identity. Keep it secret; never commit it. The
    CLI writes it to a path that `.gitignore` already excludes, with 0600
    permissions. If you lose it you can still *verify* old records (the public
    key is in them) but you can no longer *sign new ones under that identity*.
  * The **public key** is meant to be published - it travels in every record and
    in the manifest, and it is what others verify against. Pin it (via the
    published manifest / an external anchor) so a forger cannot simply re-sign a
    tampered chain under a *different* key and call it yours.

Pure standard library: the Ed25519 primitive is vendored in `_ed25519.py`
(the RFC 8032 reference), so signing adds no dependency.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

from . import _ed25519

SIG_ALG = "ed25519"


class Signer:
    """An identity: a private key plus its derived, publishable public key."""

    def __init__(self, secret: bytes):
        if len(secret) != 32:
            raise ValueError("ed25519 seed must be 32 bytes")
        self._secret = secret
        self.public_key_hex = _ed25519.secret_to_public(secret).hex()

    @classmethod
    def generate(cls) -> "Signer":
        return cls(os.urandom(32))

    @classmethod
    def from_hex(cls, secret_hex: str) -> "Signer":
        return cls(bytes.fromhex(secret_hex.strip()))

    @classmethod
    def load(cls, path: str | Path) -> "Signer":
        return cls.from_hex(Path(path).read_text())

    @property
    def secret_hex(self) -> str:
        return self._secret.hex()

    def save(self, path: str | Path) -> Path:
        """Write the private key with owner-only permissions. Never commit this."""
        path = Path(path)
        path.write_text(self.secret_hex)
        try:
            path.chmod(stat.S_IRUSR | stat.S_IWUSR)  # 0600
        except OSError:  # pragma: no cover - non-POSIX filesystems
            pass
        return path

    def sign(self, message: str | bytes) -> str:
        msg = message.encode("utf-8") if isinstance(message, str) else message
        return _ed25519.sign(self._secret, msg).hex()


def verify_signature(public_key_hex: str, signature_hex: str, message: str | bytes) -> bool:
    """True iff `signature_hex` is a valid signature of `message` under the key."""
    if not public_key_hex or not signature_hex:
        return False
    msg = message.encode("utf-8") if isinstance(message, str) else message
    try:
        return _ed25519.verify(
            bytes.fromhex(public_key_hex), msg, bytes.fromhex(signature_hex)
        )
    except (ValueError, TypeError):
        return False
