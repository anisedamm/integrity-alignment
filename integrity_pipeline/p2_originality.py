"""P2 - Originality Observation: the R3 (attribution) analogue of L2.

Like L2, P2 **describes, never judges, never blocks.** It compares a text
against a reference corpus and reports *how much* overlaps, *whether the overlap
is acknowledged* (inside quotation), and *where* - then hands a human the cases
only a human should decide. A similarity score is an observation; "this is
plagiarism" is a verdict P2 is forbidden from making.

Two things are measured together, because overlap alone is not the signal:
  - lexical overlap (word n-gram containment) against each corpus source, and
  - the acknowledged fraction of that overlap (does it sit inside quotes?).
High overlap that is acknowledged is a *reference*; high overlap that is not is
the thing to route to review.

Honest limits (see docs/p2-originality-observation.md):
  - Semantic similarity (paraphrase) needs an embedding model; it is a pluggable
    `semantic_scorer` hook, off by default - lexical overlap alone misses
    reworded copying.
  - Every threshold here (similarity_high, ack_high) is a proxy and should be
    registered/calibrated like the L1 thresholds; `acknowledged_fraction` is
    itself a noisy proxy and is undefined (n/a) for non-prose data.
  - The reference corpus is itself R2 data and must clear P1 before use.
  - `category_hint` is advisory: it biases attention, it does not decide.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Iterable

from .provenance_config import ProvenanceAuditConfig

DEFAULT_SHINGLE = 3
# Default cut-offs; the registered values live in provenance_audit_config and
# are read via ProvenanceAuditConfig (these are only the fallback).
SIMILARITY_HIGH = ProvenanceAuditConfig().similarity_high
ACK_HIGH = ProvenanceAuditConfig().ack_high

# Unicode-aware word tokens (letters/digits, accents included), minus underscore.
_WORD = re.compile(r"[^\W_]+", re.UNICODE)
# Quotation = paired double quotes (straight or curly) or paired curly singles.
# Straight single quotes are deliberately NOT treated as quotation: apostrophes
# in contractions ("don't", "it's") would otherwise bracket a whole phrase as
# "quoted" and inflate acknowledged_fraction, masking unacknowledged copying.
_QUOTED = re.compile(r'"([^"]*)"|“([^”]*)”|‘([^’]*)’')


def _tokens(text: str) -> list[str]:
    return _WORD.findall(str(text).lower())


def _shingles(tokens: list[str], n: int) -> set[str]:
    if not tokens:
        return set()
    if len(tokens) < n:
        return {" ".join(tokens)}
    return {" ".join(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


def _quoted_text(text: str) -> str:
    return " ".join(g for groups in _QUOTED.findall(str(text)) for g in groups if g)


@dataclass
class OriginalityObservation:
    """A description of a text's overlap with a corpus. Never a verdict."""

    n_shingles: int
    max_similarity: float
    matched_sources: list[str] = field(default_factory=list)
    acknowledged_fraction: float = 0.0
    lexical_score: float = 0.0
    semantic_score: float | None = None
    originality_estimate: float = 1.0
    category_hint: str = "likely original"
    overlap_spans: list[str] = field(default_factory=list)
    corpus_version: str | None = None  # which corpus snapshot this was observed against

    @property
    def needs_review(self) -> bool:
        """A routing signal (not a block): does this warrant a human look?"""
        return "flag" in self.category_hint


def _category_hint(lexical: float, semantic: float, ack: float, sim_high: float, ack_high: float) -> str:
    high_lex = lexical >= sim_high
    high_sem = semantic >= sim_high
    if not high_lex and not high_sem:
        return "likely original"
    if high_lex and ack >= ack_high:
        return "likely reference (acknowledged)"
    if high_sem and not high_lex:
        return "possibly expanded from prior work - flag for review"
    return "possibly unacknowledged overlap - flag for review"


def observe_originality(
    text: str,
    corpus: dict[str, str] | Iterable[tuple[str, str]],
    n: int = DEFAULT_SHINGLE,
    similarity_high: float | None = None,
    ack_high: float | None = None,
    semantic_scorer: Callable[[str, str], float] | None = None,
    corpus_version: str | None = None,
    config: ProvenanceAuditConfig | None = None,
) -> OriginalityObservation:
    """Describe `text`'s overlap with `corpus`. Emits, never gates.

    Lexical similarity is word n-gram *containment* (share of the text's shingles
    found in a source). `semantic_scorer(text, doc) -> [0,1]`, when supplied,
    adds a paraphrase signal (without it, the "expanded from prior" category is
    unreachable - P2 will not claim a paraphrase it cannot measure). The result
    is a description plus an advisory `category_hint`; nothing here blocks.

    Thresholds resolve as: explicit argument > `config` (e.g. loaded from the
    registry) > registered default. Known limits (see docs): whole-text
    containment misses small partial copies; `overlap_spans` are n-grams, not
    positional; the corpus is assumed to have cleared P1.
    """
    cfg = config or ProvenanceAuditConfig()
    similarity_high = cfg.similarity_high if similarity_high is None else similarity_high
    ack_high = cfg.ack_high if ack_high is None else ack_high
    items = [
        (sid, doc)
        for sid, doc in (corpus.items() if isinstance(corpus, dict) else corpus)
        if isinstance(doc, str)
    ]
    text_shingles = _shingles(_tokens(text), n) if isinstance(text, str) else set()

    if not text_shingles:
        return OriginalityObservation(
            n_shingles=0,
            max_similarity=0.0,
            category_hint="insufficient text to compare",
            corpus_version=corpus_version,
        )

    best_overlap: set[str] = set()
    best_score = 0.0
    matched: list[str] = []
    for sid, doc in items:
        overlap = text_shingles & _shingles(_tokens(doc), n)
        score = len(overlap) / len(text_shingles)
        if score > best_score:
            best_score, best_overlap = score, overlap
        if score >= similarity_high:
            matched.append(sid)

    quoted_shingles = _shingles(_tokens(_quoted_text(text)), n)
    ack = len(best_overlap & quoted_shingles) / len(best_overlap) if best_overlap else 0.0

    semantic_score = None
    if semantic_scorer is not None:
        semantic_score = max((semantic_scorer(text, doc) for _, doc in items), default=0.0)
    sem = semantic_score if semantic_score is not None else 0.0

    return OriginalityObservation(
        n_shingles=len(text_shingles),
        max_similarity=round(best_score, 3),
        matched_sources=matched,
        acknowledged_fraction=round(ack, 3),
        lexical_score=round(best_score, 3),
        semantic_score=round(semantic_score, 3) if semantic_score is not None else None,
        originality_estimate=round(1.0 - best_score, 3),
        category_hint=_category_hint(best_score, sem, ack, similarity_high, ack_high),
        overlap_spans=sorted(best_overlap)[:10],
        corpus_version=corpus_version,
    )
