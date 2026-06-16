"""Governance: make provenance act, and make collaboration count.

Two enforcement gaps the first cut left open:

Gap 3 - enforce reviews. Every threshold carried a `review_due` date that nothing
read. A lapsed review is its own false green: a line nobody has re-justified, still
silently gating. `reviews_overdue` turns each date into a gate, so the suite (and
CI) goes red the day a review lapses, forcing a re-justification or a retirement.

Multi-collaborator - the two-person rule. A sensitive threshold (the auditor's own
knobs; the authorship line a human and a mirror co-authored) should not rest on a
single signature. Entries marked `requires_two_person` must name at least two
distinct collaborators (`set_by` + `reviewers`). `under_attributed` flags any that
do not, so authorship of the rule itself is real, not nominal.

Operates on any registry file with dated, attributed entries - the same discipline
applied uniformly. Pure stdlib + pyyaml (already a dependency via L3).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .l3_alignment import load_registry_doc

# Blocks within a registry that carry their own dated, attributed thresholds.
GOVERNED_BLOCKS = ("audit_config", "authorship_audit_config")


@dataclass
class ReviewLapse:
    entry_id: str
    review_due: str
    set_by: list[str]
    days_overdue: int


@dataclass
class AttributionGap:
    entry_id: str
    collaborators: list[str]
    reason: str


def _collaborators(entry: dict) -> list[str]:
    """All distinct named collaborators on an entry (authors + reviewers)."""
    out: list[str] = []
    for key in ("set_by", "reviewers"):
        val = entry.get(key)
        if isinstance(val, str):
            out.append(val)
        elif isinstance(val, (list, tuple)):
            out.extend(str(v) for v in val)
    # distinct, order-preserving
    seen, distinct = set(), []
    for c in out:
        if c not in seen:
            seen.add(c)
            distinct.append(c)
    return distinct


def _governed_entries(path: str | Path) -> list[tuple[str, dict]]:
    """Every (id, entry) in the registry that carries a review_due / attribution."""
    doc = load_registry_doc(path)
    entries: list[tuple[str, dict]] = []
    for proxy in doc.get("proxies", []):
        entries.append((proxy.get("id", "<unnamed proxy>"), proxy))
    for block in GOVERNED_BLOCKS:
        if isinstance(doc.get(block), dict):
            entries.append((block, doc[block]))
    return entries


def reviews_overdue(path: str | Path, as_of: date | None = None) -> list[ReviewLapse]:
    """Every governed entry whose `review_due` has passed as of `as_of` (today)."""
    today = as_of or date.today()
    lapses: list[ReviewLapse] = []
    for entry_id, entry in _governed_entries(path):
        due_raw = entry.get("review_due")
        if not due_raw:
            continue
        due = date.fromisoformat(str(due_raw))
        if today > due:
            lapses.append(
                ReviewLapse(
                    entry_id=entry_id,
                    review_due=str(due_raw),
                    set_by=_collaborators(entry),
                    days_overdue=(today - due).days,
                )
            )
    return lapses


def registry_l1_mismatches(path: str | Path) -> list[str]:
    """Proxies whose registry threshold no longer matches the L1 code contract.

    A registered line that has drifted from what the code enforces is a false
    green of its own - the registry describes a gate that is not the gate. This
    turns that drift into a checkable failure.
    """
    from .l1_integrity import PROXY_THRESHOLDS

    out: list[str] = []
    for proxy in load_registry_doc(path).get("proxies", []):
        pid = proxy.get("id")
        if pid not in PROXY_THRESHOLDS:
            continue
        code = PROXY_THRESHOLDS[pid]
        reg = proxy.get("threshold")
        if not _threshold_matches(code, reg):
            out.append(f"{pid}: registry={reg!r} != code={code!r}")
    return out


def _threshold_matches(code, reg) -> bool:
    """Compare a code threshold to a registry one without crashing on a missing
    or wrongly-typed registry value (a list-valued code vs. None must not raise)."""
    if isinstance(code, (list, tuple)):
        if not isinstance(reg, (list, tuple)):
            return False
        return list(code) == list(reg)
    return code == reg


def under_attributed(path: str | Path) -> list[AttributionGap]:
    """Entries that fail their attribution requirement.

    Any governed entry must name at least one collaborator; one marked
    `requires_two_person` must name at least two distinct ones.
    """
    gaps: list[AttributionGap] = []
    for entry_id, entry in _governed_entries(path):
        collabs = _collaborators(entry)
        need = 2 if entry.get("requires_two_person") else 1
        if len(collabs) < need:
            gaps.append(
                AttributionGap(
                    entry_id=entry_id,
                    collaborators=collabs,
                    reason=(
                        f"requires {need} distinct collaborator(s), found {len(collabs)}"
                    ),
                )
            )
    return gaps
