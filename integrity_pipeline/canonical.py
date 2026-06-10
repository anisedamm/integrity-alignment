"""Canonicalization + content hashing - the WHAT of an authorship claim.

A "this was mine first" claim must fix *exact* content: two works that are
logically identical must hash identically, and any change must change the hash.
So content is **canonicalized** (deterministic serialization) before hashing -
unicode normalized (NFC), line endings normalized, structured data serialized
with sorted keys - and only then hashed.

We always compute the digest from the content; we never trust a caller-supplied
one. And we hash the *content*, so the digest can be published or timestamped
without revealing the work itself (you can prove "I held something with
fingerprint H at time T" without disclosing it). For multi-decade claims,
`content_digest_multi` dual-hashes (SHA-256 + SHA3-256) so a future break in one
algorithm does not void the fingerprint.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata

DEFAULT_ALGO = "sha256"
MULTI_ALGOS = ("sha256", "sha3_256")


def canonicalize(content) -> bytes:
    """Deterministically serialize content to bytes for hashing.

    bytes pass through unchanged (already exact). Text is NFC-normalized with
    normalized line endings. Anything else is treated as structured data and
    serialized as compact, sorted-key JSON, then normalized as text.
    """
    if isinstance(content, bytes):
        return content
    if isinstance(content, str):
        text = content
    else:
        text = json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    return text.encode("utf-8")


def content_digest(content, algo: str = DEFAULT_ALGO) -> str:
    """A `"<algo>:<hex>"` fingerprint of the canonical content."""
    h = hashlib.new(algo)
    h.update(canonicalize(content))
    return f"{algo}:{h.hexdigest()}"


def content_digest_multi(content, algos: tuple[str, ...] = MULTI_ALGOS) -> dict[str, str]:
    """Several independent digests (algorithm agility for long-term claims)."""
    return {algo: content_digest(content, algo) for algo in algos}
