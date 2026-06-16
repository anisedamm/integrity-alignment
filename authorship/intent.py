"""Gauge an input's purpose, and separate signal from noise for truth.

For a piece of incoming information, three honest questions: **is it new?** (does
it add anything not already on record), **what is its purpose?** (its contribution
to the stream), and **does it cohere?** (does it fit / get corroborated by the
corpus). From those, a defining line:

    NOISE = adds nothing new AND coheres with nothing.
    SIGNAL = it either advances the record (purpose) or reinforces it (coherence).

A duplicate that corroborates existing work is signal (it reinforces the truth); a
redundant restatement that adds nothing and is corroborated by no one is noise.
The **noise threshold** is an authored, calibrated proxy - like every threshold
here - the livable line below which a contribution does not move the truth.

"Purpose" is the information's *functional* contribution, measured - not the
author's inner intent, which no system can read. Descriptive, never a gate. Pure
standard library.
"""

from __future__ import annotations

from dataclasses import dataclass

from .alignment import compute_alignment, CORROBORATION_TARGET
from .ledger import Ledger
from .novelty import assess_novelty

# Newness below this counts as "adds nothing new". An input clears the noise line
# only if it is new (purpose >= threshold) OR independently corroborated.
NOISE_THRESHOLD = 0.2


@dataclass
class Gauge:
    novelty_verdict: str
    purpose: float            # contribution to the record (1 - similarity)
    coherence: float          # how it fits / is corroborated by the corpus
    corroborators: int        # distinct independent sources it coheres with
    classification: str       # SIGNAL | NOISE
    threshold: float

    @property
    def is_signal(self) -> bool:
        return self.classification == "SIGNAL"

    @property
    def summary(self) -> str:
        return (
            f"{self.classification}: purpose {self.purpose:.2f} "
            f"(novelty: {self.novelty_verdict}), coherence {self.coherence:.2f} "
            f"from {self.corroborators} independent source(s) "
            f"(noise threshold {self.threshold:.2f})\n"
            f"  {'advances (new) or reinforces (corroborated) the truth' if self.is_signal else 'neither new nor independently corroborated - noise for truth'}"
        )


def gauge_input(
    text: str,
    ledger: Ledger,
    *,
    noise_threshold: float = NOISE_THRESHOLD,
) -> Gauge:
    """Gauge purpose + coherence of `text` and classify it SIGNAL or NOISE.

    SIGNAL when it is new (purpose >= threshold) or independently corroborated by
    at least `CORROBORATION_TARGET` distinct sources; NOISE when it is neither -
    a redundant restatement that adds nothing and that no independent source backs.
    """
    novelty = assess_novelty(text, ledger)
    alignment = compute_alignment(text, ledger)
    corroborators = len(alignment.corroborating_sources)
    is_signal = alignment.purpose >= noise_threshold or corroborators >= CORROBORATION_TARGET
    return Gauge(
        novelty_verdict=novelty.verdict,
        purpose=alignment.purpose,
        coherence=alignment.truth,
        corroborators=corroborators,
        classification="SIGNAL" if is_signal else "NOISE",
        threshold=noise_threshold,
    )
