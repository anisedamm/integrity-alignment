"""Fingerprinting: turn an artifact into signals we can recognise and verify.

Two different jobs live here, and the framework keeps them apart on purpose:

  * **Integrity** - a cryptographic hash of the bytes (and of the *normalised*
    text). Identical hash => the artifact is byte-for-byte (or word-for-word)
    what was registered. This is exact and unforgeable; it answers "has this
    been tampered with?"

  * **Recognition** - a MinHash signature over token shingles. This is a
    *similarity* signal: it survives paraphrase, reformatting and partial
    quotation, so it can recognise a framework that has been reworded rather
    than copied verbatim. It is a **proxy** for authorship, never a proof -
    two people can independently write similar things, and a determined copier
    can rewrite far enough to evade it. The whole framework treats this number
    with the suspicion a proxy deserves (see docs/authorship-flow.md).

Pure standard library, so the package adds no dependencies to the repo.
"""

from __future__ import annotations

import hashlib
import random
import re
from dataclasses import dataclass

# Recognition parameters. Shingle size trades specificity (large k -> only near
# verbatim runs match) against recall (small k -> more incidental collisions).
# k=3 keys on distinctive 3-word phrasing: it survives paraphrase yet does not
# collide with unrelated prose. num_perm sets the resolution of the MinHash
# Jaccard estimate (wider -> the estimate tracks the true Jaccard more closely).
SHINGLE_K = 3
NUM_PERM = 128

# Universal-hashing constants for the MinHash permutations.
_MERSENNE_PRIME = (1 << 61) - 1
_MAX_HASH = (1 << 32) - 1
_PERM_SEED = 20260601  # fixed so signatures are reproducible across machines


def _make_permutations(num_perm: int) -> list[tuple[int, int]]:
    rng = random.Random(_PERM_SEED)
    return [
        (rng.randint(1, _MERSENNE_PRIME - 1), rng.randint(0, _MERSENNE_PRIME - 1))
        for _ in range(num_perm)
    ]


_PERMUTATIONS = _make_permutations(NUM_PERM)


def normalize(text: str) -> str:
    """Lowercase, strip punctuation to spaces, collapse whitespace.

    Normalisation is what lets recognition see through cosmetic edits
    (capitalisation, spacing, punctuation). It is deliberately lossy: the
    *content* hash below is taken over the raw bytes so exact-tamper detection
    is never weakened by this step.
    """
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def shingles(text: str, k: int = SHINGLE_K) -> frozenset[str]:
    """Word k-grams of the normalised text.

    Falls back to unigrams when the text is shorter than k words, so even a
    one-line artifact produces a usable (if weak) signature rather than none.
    """
    tokens = normalize(text).split()
    if not tokens:
        return frozenset()
    if len(tokens) < k:
        return frozenset(tokens)
    return frozenset(
        " ".join(tokens[i : i + k]) for i in range(len(tokens) - k + 1)
    )


def _shingle_hash(shingle: str) -> int:
    return int.from_bytes(hashlib.blake2b(shingle.encode(), digest_size=8).digest(), "big")


def _minhash(shingle_set: frozenset[str]) -> tuple[int, ...]:
    """MinHash signature: for each permutation, the min hash over all shingles."""
    if not shingle_set:
        return tuple([_MAX_HASH] * NUM_PERM)
    base = [(_shingle_hash(s) % _MERSENNE_PRIME) for s in shingle_set]
    sig = []
    for a, b in _PERMUTATIONS:
        sig.append(min(((a * h + b) % _MERSENNE_PRIME) % _MAX_HASH for h in base))
    return tuple(sig)


@dataclass(frozen=True)
class Fingerprint:
    """Everything we need to both verify and recognise an artifact."""

    content_hash: str       # sha256 of the raw bytes  -> exact tamper check
    normalized_hash: str    # sha256 of normalised text -> verbatim-modulo-format
    n_shingles: int         # size of the shingle set   -> confidence context
    signature: tuple[int, ...]  # MinHash                -> similarity proxy

    def as_dict(self) -> dict:
        return {
            "content_hash": self.content_hash,
            "normalized_hash": self.normalized_hash,
            "n_shingles": self.n_shingles,
            "signature": list(self.signature),
        }


def fingerprint(text: str) -> Fingerprint:
    """Compute the integrity hashes and the recognition signature for `text`."""
    raw = text.encode("utf-8")
    norm = normalize(text)
    sset = shingles(text)
    return Fingerprint(
        content_hash=hashlib.sha256(raw).hexdigest(),
        normalized_hash=hashlib.sha256(norm.encode("utf-8")).hexdigest(),
        n_shingles=len(sset),
        signature=_minhash(sset),
    )


def fingerprint_bytes(data: bytes) -> Fingerprint:
    """Fingerprint arbitrary bytes - text gets the full treatment, binary (a photo,
    audio, ...) gets a content hash for integrity and an empty recognition
    signature, so it is documented and tamper-checkable but never falsely 'matched'.
    """
    try:
        return fingerprint(data.decode("utf-8"))
    except UnicodeDecodeError:
        h = hashlib.sha256(data).hexdigest()
        return Fingerprint(
            content_hash=h,
            normalized_hash=h,
            n_shingles=0,
            signature=tuple([_MAX_HASH] * NUM_PERM),
        )


def jaccard(sig_a: tuple[int, ...], sig_b: tuple[int, ...]) -> float:
    """Estimated Jaccard similarity of two MinHash signatures, in [0, 1].

    Returns 0.0 when either side carries no real shingles, so an empty or
    near-empty artifact can never be 'recognised' as someone's work.
    """
    if not sig_a or not sig_b or len(sig_a) != len(sig_b):
        return 0.0
    empty = tuple([_MAX_HASH] * len(sig_a))
    if sig_a == empty or sig_b == empty:
        return 0.0
    return sum(1 for x, y in zip(sig_a, sig_b) if x == y) / len(sig_a)
