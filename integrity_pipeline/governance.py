"""Registry governance: enforce that every authored threshold gets re-justified.

Provenance is inert if nothing acts on it. `proxy_registry.yaml` records a
`review_due` date for every proxy and every audit-config threshold; this module
turns that record into a gate. A lapsed review is its own kind of false green -
a line nobody has questioned in months but everyone still trusts - so an overdue
threshold is surfaced and (in the test suite / CI) fails the build.

This is design rule 2 ("every threshold carries its provenance") given teeth:
the provenance now expires, and expiry is enforced.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .l3_alignment import read_registry_file


@dataclass
class OverdueReview:
    """A registered threshold whose review_due date has passed."""

    item_id: str
    kind: str  # "proxy" or "audit_config"
    review_due: date
    days_overdue: int

    def __str__(self) -> str:
        return (
            f"{self.kind} '{self.item_id}' review was due {self.review_due} "
            f"({self.days_overdue} days overdue)"
        )


def _parse_date(value) -> date:
    """Accept either a YAML date or an ISO string (registry quotes its dates)."""
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def reviews_overdue(
    registry_path: str | Path,
    as_of: date | None = None,
) -> list[OverdueReview]:
    """Return every proxy and audit-config threshold past its review_due date.

    `as_of` defaults to today, so calling this from a test makes CI go red the
    day a review lapses - the enforcement the registry's dates otherwise only
    suggest. Pass an explicit date to audit against a fixed point in time.
    """
    as_of = as_of or date.today()
    data = read_registry_file(registry_path)
    overdue: list[OverdueReview] = []

    for proxy in data.get("proxies", []):
        if "review_due" not in proxy:
            continue
        due = _parse_date(proxy["review_due"])
        if due < as_of:
            overdue.append(
                OverdueReview(proxy["id"], "proxy", due, (as_of - due).days)
            )

    for name, cfg in (data.get("audit_config") or {}).items():
        if not isinstance(cfg, dict) or "review_due" not in cfg:
            continue
        due = _parse_date(cfg["review_due"])
        if due < as_of:
            overdue.append(
                OverdueReview(name, "audit_config", due, (as_of - due).days)
            )

    return overdue
