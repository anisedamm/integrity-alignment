"""Alignment of a piece of information within the stream of known knowledge.

    alignment = purpose x truth

A graded, *descriptive* reading of where one piece of information sits relative to
the recorded corpus. It never gates or blocks (it is L2-Observation-shaped); it
describes, so a human or a downstream policy can decide what it means.

  * **purpose** - its contribution to the stream of known knowledge: how much it
    adds that is not already on record. Taken from novelty (1 - similarity to the
    corpus): a duplicate adds nothing (0); genuinely new material adds a lot (->1).

  * **truth** - how well it fits the whole of the recorded knowledge. A *coherence*
    proxy, not an oracle of Truth (no system can reveal that - the cardinal limit
    this project keeps): the corpus must be sound (the chain verifies), the
    information must be corroborated by distinct sources it coheres with, and it
    must not cohere with material that has been retracted or tainted.

Because it is a product, the quadrants are meaningful and honest:
  - high purpose, low truth  -> new but not yet corroborated (purposeful, unaligned)
  - low purpose, high truth   -> coheres but adds little (a restatement)
  - high x high               -> adds to, and fits, the body of knowledge
  - low x low                 -> neither new nor corroborated

Low alignment for brand-new work is a *description* (it has not been corroborated
yet), never a judgement of worth - the system still protects it in full.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .ledger import Ledger
from .novelty import assess_novelty
from .recognise import RECOGNITION_THRESHOLD, Recogniser
from .revocation import resweep

# Distinct corroborating sources for full corroboration. More independent
# sources that cohere with a claim is stronger evidence it fits the whole.
CORROBORATION_TARGET = 2


@dataclass
class Alignment:
    purpose: float                 # contribution to the stream [0,1]
    truth: float                   # coherence with the recorded corpus [0,1]
    novelty_verdict: str
    corroborating_sources: list[str] = field(default_factory=list)
    soundness_ok: bool = True
    contradicted: bool = False

    @property
    def value(self) -> float:
        return round(self.purpose * self.truth, 4)

    @property
    def gloss(self) -> str:
        hi_p, hi_t = self.purpose >= 0.5, self.truth >= 0.5
        if hi_p and hi_t:
            return "adds to, and fits, the body of knowledge"
        if hi_p and not hi_t:
            return "new but not yet corroborated (purposeful, not yet aligned)"
        if not hi_p and hi_t:
            return "coheres but adds little (a restatement)"
        return "neither new nor corroborated"

    @property
    def verdict(self) -> str:
        return (
            f"alignment = purpose({self.purpose:.2f}) x truth({self.truth:.2f}) "
            f"= {self.value:.2f}  ->  {self.gloss}"
        )

    @property
    def summary(self) -> str:
        basis = [
            f"  purpose: {self.purpose:.2f}  (novelty: {self.novelty_verdict})",
            f"  truth:   {self.truth:.2f}  (corpus sound: {self.soundness_ok}; "
            f"corroborated by: {self.corroborating_sources or 'none'}"
            + ("; coheres with retracted/tainted material" if self.contradicted else "")
            + ")",
            "  note: truth is corpus-coherence, a proxy - not a verdict on absolute truth.",
        ]
        return self.verdict + "\n" + "\n".join(basis)


def compute_alignment(
    text: str,
    ledger: Ledger,
    *,
    corroboration_target: int = CORROBORATION_TARGET,
) -> Alignment:
    """Describe where `text` sits in the corpus: alignment = purpose x truth."""
    novelty = assess_novelty(text, ledger)
    purpose = novelty.novelty   # 1 - best similarity: how much is not already on record

    recognition = Recogniser(ledger).recognise(text)
    matches = [
        c for c in recognition.candidates
        if c.exact_match or c.similarity >= RECOGNITION_THRESHOLD
    ]

    # truth = soundness x corroboration x (not contradicted)
    chain = ledger.verify()
    soundness_ok = chain.ok and chain.signatures_ok

    corroborating = sorted({c.author for c in matches})
    corroboration = min(1.0, len(corroborating) / max(corroboration_target, 1))

    sweep = resweep(ledger)
    contradicted = any(c.record_id in sweep.affected for c in matches)

    truth = (1.0 if soundness_ok else 0.0) * corroboration * (0.0 if contradicted else 1.0)

    return Alignment(
        purpose=round(purpose, 4),
        truth=round(truth, 4),
        novelty_verdict=novelty.verdict,
        corroborating_sources=corroborating,
        soundness_ok=soundness_ok,
        contradicted=contradicted,
    )
