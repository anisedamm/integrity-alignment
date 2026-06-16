"""Novelty: is this new information, or something already imprinted?

Answers the third question - "is it new?" - by measuring a candidate against
the corpus already in the ledger. It reuses the recogniser's fingerprints, so
novelty and recognition are two readings of the same similarity, not two
independent guesses.

Three verdicts, by how much of the candidate is already accounted for:

  * DUPLICATE   - hash-identical to an imprint; nothing new at all.
  * RESTATEMENT - very high similarity; the same information, reworded.
  * DERIVATION  - clears the recognition line but not the restatement line;
                  builds on prior work and adds some new material.
  * NOVEL       - no near match in the corpus.

Honesty, as everywhere here: NOVEL means "new *relative to what you have
imprinted*", never "new to the world". It is a proxy for originality scoped to
your own record - which is exactly what you need to protect *your* expansion
without claiming to have searched all of human knowledge.
"""

from __future__ import annotations

from dataclasses import dataclass

from .fingerprint import fingerprint, jaccard
from .ledger import Ledger, RETRACTION_KIND
from .recognise import RECOGNITION_THRESHOLD

# Above this similarity the candidate carries essentially no new information
# relative to the match - it is a restatement rather than a derivation.
RESTATEMENT_THRESHOLD = 0.85


@dataclass
class NoveltyAssessment:
    verdict: str                 # NOVEL | DERIVATION | RESTATEMENT | DUPLICATE
    closest_id: str | None
    closest_title: str | None
    similarity: float            # best Jaccard against the corpus, in [0, 1]
    novelty: float               # estimated fraction not already imprinted

    @property
    def is_new(self) -> bool:
        return self.verdict in ("NOVEL", "DERIVATION")

    @property
    def summary(self) -> str:
        if self.closest_id is None:
            return "NOVEL - the ledger is empty; nothing to compare against"
        if self.verdict == "DUPLICATE":
            return f"DUPLICATE of '{self.closest_title}' - already imprinted, nothing new"
        if self.verdict == "RESTATEMENT":
            return (
                f"RESTATEMENT of '{self.closest_title}' "
                f"(similarity {self.similarity:.2f}) - the same information, reworded"
            )
        if self.verdict == "DERIVATION":
            return (
                f"DERIVATION building on '{self.closest_title}' "
                f"(~{self.novelty:.0%} new relative to your corpus)"
            )
        return (
            f"NOVEL - closest imprint '{self.closest_title}' is only "
            f"{self.similarity:.2f} similar; this is new relative to your corpus"
        )


def assess_novelty(
    text: str,
    ledger: Ledger,
    *,
    recognition_threshold: float = RECOGNITION_THRESHOLD,
    restatement_threshold: float = RESTATEMENT_THRESHOLD,
) -> NoveltyAssessment:
    """Assess how much of `text` is new relative to what `ledger` holds."""
    fp = fingerprint(text)
    best_sim = 0.0
    best = None  # (id, title, exact)

    for rec in ledger.records:
        if rec.kind == RETRACTION_KIND:
            continue  # retractions are not works; they don't count toward novelty
        exact = (
            fp.content_hash == rec.content_hash
            or fp.normalized_hash == rec.normalized_hash
        )
        sim = 1.0 if exact else jaccard(fp.signature, tuple(rec.signature))
        if best is None or sim > best_sim or (exact and sim >= best_sim):
            best_sim, best = sim, (rec.id, rec.title, exact)

    if best is None:
        return NoveltyAssessment("NOVEL", None, None, 0.0, 1.0)

    closest_id, closest_title, exact = best
    if exact:
        verdict = "DUPLICATE"
    elif best_sim >= restatement_threshold:
        verdict = "RESTATEMENT"
    elif best_sim >= recognition_threshold:
        verdict = "DERIVATION"
    else:
        verdict = "NOVEL"

    return NoveltyAssessment(
        verdict=verdict,
        closest_id=closest_id,
        closest_title=closest_title,
        similarity=round(best_sim, 4),
        novelty=round(1.0 - best_sim, 4),
    )
