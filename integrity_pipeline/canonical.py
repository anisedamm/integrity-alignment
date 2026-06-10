"""Canonicalization + content hashing - the WHAT of an authorship claim.

A "this was mine first" claim must fix content so that (a) two genuinely
different works can never share a fingerprint (no collisions = no forgery), and
(b) the same work fingerprints identically on any machine (determinism), because
an external timestamp can only anchor a fingerprint that is reproducible.

Two *different* claims live here and must never be conflated:

  - **raw_digest** fixes the EXACT bytes (a string is its UTF-8 bytes, verbatim).
    This is what an authorship claim binds and what gets timestamped - it can say
    "these exact bytes were mine at time T".
  - **content_digest** fixes the *canonical* form (unicode NFC, normalized line
    endings, sorted-key JSON). This deliberately widens the equivalence class so
    "café typed two ways" matches - it is for *matching/dedup*, not the binding.

Every digest is **domain-separated** by input class (bytes / canonical-text /
raw-text / structured-json) with a tag prefixed before hashing, so a string can
never collide with the bytes it encodes, nor with a structure whose JSON it
happens to equal. For long-lived claims, `fingerprint` commits to *several*
algorithms at once, so dropping the strong hash after a future break is itself a
mismatch. Digests are always computed from content - never trusted from a caller.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata

DEFAULT_ALGO = "sha256"
MULTI_ALGOS = ("sha256", "sha3_256")

# Domain-separation tags: different input classes hash into disjoint spaces.
_TAG_BYTES = b"\x00bytes:"
_TAG_TEXT = b"\x01text:"        # canonicalized text (NFC, normalized newlines)
_TAG_RAWTEXT = b"\x02rawtext:"  # exact UTF-8 of a string, no normalization
_TAG_JSON = b"\x03json:"        # canonical JSON of structured content


class UnsupportedContentError(TypeError):
    """Raised when content cannot be canonicalized (e.g. a set, datetime, NaN)."""


def _norm_text(text: str) -> str:
    return unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")


def _hash(data: bytes, algo: str) -> str:
    h = hashlib.new(algo)
    h.update(data)
    return f"{algo}:{h.hexdigest()}"


def _canonical_payload(content) -> tuple[bytes, bytes]:
    if isinstance(content, bytes):
        return _TAG_BYTES, content
    if isinstance(content, str):
        return _TAG_TEXT, _norm_text(content).encode("utf-8")
    try:
        text = json.dumps(
            content, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        )
    except (TypeError, ValueError) as exc:  # non-serializable, or NaN/Infinity
        raise UnsupportedContentError(
            f"cannot canonicalize {type(content).__name__}: {exc}"
        ) from exc
    return _TAG_JSON, _norm_text(text).encode("utf-8")


def canonicalize(content) -> bytes:
    """Domain-tagged canonical bytes (NFC/normalized newlines for text/json)."""
    tag, payload = _canonical_payload(content)
    return tag + payload


def content_digest(content, algo: str = DEFAULT_ALGO) -> str:
    """A `"<algo>:<hex>"` fingerprint of the *canonical* content (for matching)."""
    return _hash(canonicalize(content), algo)


def raw_digest(content, algo: str = DEFAULT_ALGO) -> str:
    """A `"<algo>:<hex>"` fingerprint of the *exact* bytes (the authorship binding).

    Accepts only bytes or str (a str is hashed as its verbatim UTF-8, with no
    normalization), because an exact-content claim cannot be made about a lossy
    re-serialization of structured data.
    """
    if isinstance(content, bytes):
        data = _TAG_BYTES + content
    elif isinstance(content, str):
        data = _TAG_RAWTEXT + content.encode("utf-8")
    else:
        raise UnsupportedContentError("raw_digest accepts only bytes or str (exact content)")
    return _hash(data, algo)


def content_digest_multi(content, algos: tuple[str, ...] = MULTI_ALGOS) -> dict[str, str]:
    """The canonical digest under each algorithm (see `fingerprint` to bind them)."""
    return {algo: content_digest(content, algo) for algo in algos}


def fingerprint(content, algos: tuple[str, ...] = MULTI_ALGOS) -> str:
    """A single fingerprint that COMMITS to every algorithm's digest at once.

    Returned as `"multi-<algo>:<hex>"`. Because it hashes the whole sorted set of
    (algo, digest) pairs, an attacker cannot drop the strong hash after it breaks
    and present only the weak one - the omission is itself a mismatch.
    """
    digests = content_digest_multi(content, algos)
    commitment = ";".join(f"{a}={digests[a]}" for a in sorted(digests)).encode("utf-8")
    return f"multi-{_hash(_TAG_JSON + commitment, DEFAULT_ALGO)}"
