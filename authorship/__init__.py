"""Authorship: recognise a framework as sourced from an individual, and keep a
tamper-evident, timestamped record of who authored what.

Two capabilities, built on the integrity pipeline's core thesis - *a green
check is a proxy, not a proof*:

  * **Recognition** (`Recogniser`) - a similarity model that attributes a
    candidate artifact to a registered author. It reports VERBATIM identity as
    proof but RECOGNISED similarity only as a proxy for authorship.
  * **Ledger** (`Ledger`) - an append-only, hash-chained log that documents
    original authorship with timestamps and can prove it has not been tampered
    with via `verify()`.

The honest framing of every output - what is proof, what is only a proxy, and
what a timestamp does and does not establish - is the point, and mirrors how
the data pipeline treats its own gates (see docs/authorship-flow.md).
"""

from .fingerprint import Fingerprint, fingerprint, jaccard, normalize, shingles
from .ledger import AuthorshipRecord, ChainVerification, Ledger
from .recognise import (
    Attribution,
    Recogniser,
    RecognitionResult,
    RECOGNITION_THRESHOLD,
)

__all__ = [
    "Fingerprint",
    "fingerprint",
    "jaccard",
    "normalize",
    "shingles",
    "AuthorshipRecord",
    "ChainVerification",
    "Ledger",
    "Attribution",
    "Recogniser",
    "RecognitionResult",
    "RECOGNITION_THRESHOLD",
]
