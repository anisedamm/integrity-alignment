"""Infringement monitoring - reverse-P2, the enforcement arm of authorship.

P2 scores a *new* text against a corpus ("how much of this is someone else's?").
Reversed, the same containment machinery asks the enforcement question: **does my
protected work appear in this external text?** For each protected work W and an
external text E, it measures the share of W's content found in E (containment of
W in E), and - separately, in E's own quotation - whether E *acknowledges* the
borrowing.

Honest by construction, like the rest of the project:
  - It finds **copies**, it never **proves copying**. High overlap can be
    independent creation, common knowledge, or E legitimately quoting you.
  - High overlap that E **acknowledges** (quotes/cites) is lawful use, not
    infringement - surfaced distinctly.
  - The output is a **candidate flag for human/legal review**, never a verdict.
A match names the protected `record_id`; `build_proof(ledger, record_id)` then
yields the dated, verifiable evidence that the work was yours first.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .p2_originality import _tokens, _shingles, _quoted_text, DEFAULT_SHINGLE
from .provenance_config import ProvenanceAuditConfig


@dataclass
class InfringementMatch:
    protected_record_id: str
    similarity: float            # share of YOUR work found in the external text
    acknowledged_fraction: float  # share of that overlap the external text quotes
    overlap_spans: list[str]
    hint: str                    # advisory routing, never a verdict


@dataclass
class MonitorReport:
    matches: list[InfringementMatch] = field(default_factory=list)

    @property
    def candidates(self) -> list[InfringementMatch]:
        """Matches that are unacknowledged - the ones worth a human/legal look."""
        return [m for m in self.matches if "candidate" in m.hint]

    @property
    def headline(self) -> str:
        return (
            f"monitor: {len(self.matches)} match(es), {len(self.candidates)} "
            f"unacknowledged candidate(s) for review (copies found, not proven)"
        )


def _hint(acknowledged: float, ack_high: float) -> str:
    if acknowledged >= ack_high:
        return "acknowledged use (cited) - likely lawful"
    return "candidate unacknowledged reproduction - for human/legal review"


def scan_for_infringement(
    external_text: str,
    protected: dict[str, str],
    *,
    threshold: float | None = None,
    n: int = DEFAULT_SHINGLE,
    config: ProvenanceAuditConfig | None = None,
) -> MonitorReport:
    """Find which `protected` works (record_id -> content) appear in `external_text`.

    `threshold` is the minimum share of a protected work that must appear before
    it is flagged (defaults to the registered similarity_high). Matches are sorted
    most-similar first; each carries whether the external text acknowledged it.
    """
    cfg = config or ProvenanceAuditConfig()
    threshold = cfg.similarity_high if threshold is None else threshold

    ext_shingles = _shingles(_tokens(external_text), n)
    ext_quoted = _shingles(_tokens(_quoted_text(external_text)), n)

    matches: list[InfringementMatch] = []
    for record_id, work in protected.items():
        work_shingles = _shingles(_tokens(work), n)
        if not work_shingles:
            continue
        overlap = work_shingles & ext_shingles
        similarity = len(overlap) / len(work_shingles)
        if similarity < threshold:
            continue
        acknowledged = len(overlap & ext_quoted) / len(overlap) if overlap else 0.0
        matches.append(
            InfringementMatch(
                protected_record_id=record_id,
                similarity=round(similarity, 3),
                acknowledged_fraction=round(acknowledged, 3),
                overlap_spans=sorted(overlap)[:10],
                hint=_hint(acknowledged, cfg.ack_high),
            )
        )

    matches.sort(key=lambda m: m.similarity, reverse=True)
    return MonitorReport(matches)
