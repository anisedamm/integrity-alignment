"""Recognition: does this artifact source from a framework someone registered?

This is the "model that recognises a specific framework as sourced from an
individual". It is a similarity nearest-neighbour over the ledger: fingerprint
the candidate, compare it to every registered work, and rank the authors whose
work it most resembles.

It returns three tiers of claim, strongest first - and it is built to never
overstate which tier it is in:

  1. **VERBATIM**  - content/normalised hash identical to a registered work.
     This is proof of byte/word identity, not merely similarity.
  2. **RECOGNISED** - MinHash similarity at or above `threshold`. This is a
     *proxy* for authorship: strong evidence of derivation, never a verdict on
     who is the rightful author. Independent similar work and aggressive
     paraphrase both live in the gap this tier cannot close.
  3. **UNRECOGNISED** - nothing clears the line.

Keeping "proof" (tier 1) and "proxy" (tier 2) in different words is the same
discipline the integrity pipeline uses to keep a verdict from masquerading as
understanding.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .fingerprint import fingerprint, jaccard
from .ledger import Ledger, NON_WORK_KINDS

# Default line above which a similarity is reported as a recognised match:
# "the candidate shares at least this fraction of its distinctive 3-word
# phrasing with a registered work." Authored and calibrated, exactly like an L1
# threshold - and just as much a proxy: it is the livable approximation of
# "this is derived from that", set to favour recall (flag for review) over
# silent misses, because tier 2 is explicitly evidence, not a verdict.
RECOGNITION_THRESHOLD = 0.2


@dataclass
class Attribution:
    """How strongly a candidate resembles one registered work."""

    record_id: str
    author: str
    title: str
    similarity: float            # estimated Jaccard in [0, 1]
    exact_match: bool            # content or normalised hash identical
    recorded_at: str
    created_claimed: str | None = None


@dataclass
class RecognitionResult:
    tier: str                    # VERBATIM | RECOGNISED | UNRECOGNISED
    best: Attribution | None
    candidates: list[Attribution] = field(default_factory=list)
    threshold: float = RECOGNITION_THRESHOLD

    @property
    def verdict(self) -> str:
        if self.best is None:
            return "no registered framework recognised - ledger is empty"
        if self.tier == "VERBATIM":
            kind = "content" if self.best.exact_match else "normalised"
            return (
                f"VERBATIM match to {self.best.author}'s '{self.best.title}' "
                f"({kind} hash identical) - proof of identity, recorded "
                f"{self.best.recorded_at}"
            )
        if self.tier == "RECOGNISED":
            return (
                f"RECOGNISED as sourced from {self.best.author}'s "
                f"'{self.best.title}' (similarity {self.best.similarity:.2f} "
                f">= {self.threshold:.2f}) - a proxy for authorship, not proof"
            )
        return (
            f"UNRECOGNISED - closest is {self.best.author}'s '{self.best.title}' "
            f"at {self.best.similarity:.2f}, below threshold {self.threshold:.2f}"
        )


class Recogniser:
    """Attribute candidate artifacts against the works held in a ledger."""

    def __init__(self, ledger: Ledger, threshold: float = RECOGNITION_THRESHOLD):
        self.ledger = ledger
        self.threshold = threshold

    def recognise(self, text: str) -> RecognitionResult:
        fp = fingerprint(text)
        candidates: list[Attribution] = []

        for rec in self.ledger.records:
            if rec.kind in NON_WORK_KINDS:
                continue  # retractions/contradictions are metadata, not works
            exact = (
                fp.content_hash == rec.content_hash
                or fp.normalized_hash == rec.normalized_hash
            )
            sim = 1.0 if exact else jaccard(fp.signature, tuple(rec.signature))
            candidates.append(
                Attribution(
                    record_id=rec.id,
                    author=rec.author,
                    title=rec.title,
                    similarity=round(sim, 4),
                    exact_match=exact,
                    recorded_at=rec.recorded_at,
                    created_claimed=rec.created_claimed,
                )
            )

        candidates.sort(key=lambda a: (a.exact_match, a.similarity), reverse=True)

        if not candidates:
            return RecognitionResult("UNRECOGNISED", None, [], self.threshold)

        best = candidates[0]
        if best.exact_match:
            tier = "VERBATIM"
        elif best.similarity >= self.threshold:
            tier = "RECOGNISED"
        else:
            tier = "UNRECOGNISED"

        return RecognitionResult(tier, best, candidates, self.threshold)
