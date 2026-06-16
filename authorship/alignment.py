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

from .fingerprint import jaccard
from .ledger import Ledger, NON_WORK_KINDS
from .novelty import RESTATEMENT_THRESHOLD, assess_novelty
from .recognise import RECOGNITION_THRESHOLD, Recogniser
from .revocation import disputed_ids, resweep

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
    influence: int = 0             # distinct downstream pieces that build on it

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
            f"  influence: {self.influence} downstream piece(s) build on it (accrues over time)",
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


def _descendants(record_id: str, records: list) -> set[str]:
    """Every piece that transitively builds on `record_id` (via parents)."""
    children: dict[str, set[str]] = {}
    for r in records:
        if r.kind in NON_WORK_KINDS:
            continue
        for p in r.parents:
            children.setdefault(p, set()).add(r.id)
    seen: set[str] = set()
    stack = [record_id]
    while stack:
        for child in children.get(stack.pop(), ()):
            if child not in seen:
                seen.add(child)
                stack.append(child)
    return seen


def _novelty_label(best_prior: float, exact: bool) -> str:
    if exact or best_prior >= 0.999:
        return "DUPLICATE"
    if best_prior >= RESTATEMENT_THRESHOLD:
        return "RESTATEMENT"
    if best_prior >= RECOGNITION_THRESHOLD:
        return "DERIVATION"
    return "NOVEL"


def alignment_of(
    record_id: str,
    ledger: Ledger,
    *,
    corroboration_target: int = CORROBORATION_TARGET,
) -> Alignment:
    """Alignment of an already-imprinted piece, computed against the CURRENT corpus.

    This is what accrues: `purpose` is fixed (novelty at creation, measured only
    against the pieces that preceded it in the chain), but `truth` rises over time
    as distinct *other* authors corroborate the piece - by independently restating
    it or by deriving from it - and its influence (downstream pieces) grows.
    """
    records = [r for r in ledger.records]
    # Use the latest record for this id (a re-imprint appends a new version).
    rec, pos = None, -1
    for i, r in enumerate(records):
        if r.id == record_id and r.kind not in NON_WORK_KINDS:
            rec, pos = r, i
    if rec is None:
        raise KeyError(f"no record '{record_id}' in the ledger")
    prior = [r for r in records[:pos] if r.kind not in NON_WORK_KINDS]

    # purpose = novelty at creation: contribution beyond what already existed.
    exact_prior = any(
        rec.content_hash == p.content_hash or rec.normalized_hash == p.normalized_hash
        for p in prior
    )
    best_prior = 1.0 if exact_prior else max(
        (jaccard(tuple(rec.signature), tuple(p.signature)) for p in prior), default=0.0
    )
    purpose = round(1.0 - best_prior, 4)

    # truth accrues: distinct OTHER authors who corroborate this piece, whether by
    # building on it (descendants) or by independently restating it (overlap).
    chain = ledger.verify()
    soundness_ok = chain.ok and chain.signatures_ok
    descendants = _descendants(record_id, records)

    corroborators: set[str] = set()
    for other in records:
        if other.kind in NON_WORK_KINDS or other.id == record_id:
            continue
        if other.author == rec.author:
            continue  # corroboration must be independent of the author
        overlaps = (
            other.content_hash == rec.content_hash
            or other.normalized_hash == rec.normalized_hash
            or jaccard(tuple(other.signature), tuple(rec.signature)) >= RECOGNITION_THRESHOLD
        )
        if other.id in descendants or overlaps:
            corroborators.add(other.author)

    corroboration = min(1.0, len(corroborators) / max(corroboration_target, 1))
    contradicted = record_id in (resweep(ledger).affected | disputed_ids(ledger))
    truth = (1.0 if soundness_ok else 0.0) * corroboration * (0.0 if contradicted else 1.0)

    return Alignment(
        purpose=purpose,
        truth=round(truth, 4),
        novelty_verdict=_novelty_label(best_prior, exact_prior),
        corroborating_sources=sorted(corroborators),
        soundness_ok=soundness_ok,
        contradicted=contradicted,
        influence=len(descendants),
    )
