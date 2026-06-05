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

from .l1_integrity import PROXY_THRESHOLDS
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

    A threshold is overdue once its `review_due` date is strictly in the past
    (the due date itself is its last valid day). `as_of` defaults to today, so
    calling this from a test makes CI go red the day after a review lapses -
    the enforcement the registry's dates otherwise only suggest. Pass an
    explicit date to audit against a fixed point in time.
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

    for block_name in ("audit_config", "provenance_audit_config"):
        for name, cfg in (data.get(block_name) or {}).items():
            if not isinstance(cfg, dict) or "review_due" not in cfg:
                continue
            due = _parse_date(cfg["review_due"])
            if due < as_of:
                overdue.append(
                    OverdueReview(name, block_name, due, (as_of - due).days)
                )

    return overdue


def scan_registry_reviews(
    registry_path: str | Path,
    list_key: str,
    kind: str,
    as_of: date | None = None,
) -> list[OverdueReview]:
    """Overdue review_due entries under `list_key` in any registry file.

    Generalises reviews_overdue beyond proxy_registry.yaml so the trusted-source
    and rights registries get the same lapsed-review enforcement - their
    review_due dates are otherwise recorded but inert.
    """
    as_of = as_of or date.today()
    if not Path(registry_path).exists():
        return []
    data = read_registry_file(registry_path)
    overdue: list[OverdueReview] = []
    for entry in data.get(list_key, []):
        if not isinstance(entry, dict) or "review_due" not in entry:
            continue
        due = _parse_date(entry["review_due"])
        if due < as_of:
            overdue.append(OverdueReview(entry.get("id", "?"), kind, due, (as_of - due).days))
    return overdue


def all_reviews_overdue(
    proxy_registry_path: str | Path = "proxy_registry.yaml",
    source_registry_path: str | Path = "trusted_source_registry.yaml",
    rights_registry_path: str | Path = "rights_registry.yaml",
    as_of: date | None = None,
) -> list[OverdueReview]:
    """Lapsed reviews across ALL three governed registries (proxy, source, rights)."""
    as_of = as_of or date.today()
    overdue: list[OverdueReview] = []
    if Path(proxy_registry_path).exists():
        overdue += reviews_overdue(proxy_registry_path, as_of)
    overdue += scan_registry_reviews(source_registry_path, "sources", "source", as_of)
    overdue += scan_registry_reviews(rights_registry_path, "grants", "grant", as_of)
    return overdue


def _threshold_matches(got, want) -> bool:
    """Compare a registry threshold to the L1 value, normalising list/tuple.

    Tolerates a missing (`None`) registry threshold - that is a mismatch to
    report, not a crash: `list(None)` must never be reached.
    """
    if isinstance(want, (list, tuple)):
        return isinstance(got, (list, tuple)) and list(got) == list(want)
    return got == want


def registry_l1_mismatches(registry_path: str | Path) -> list[str]:
    """Check the registry and the L1 code have not drifted apart.

    A proxy registry is only worth its weight if it actually mirrors the gates
    it claims to. This catches the three silent failures: an L1 threshold with
    no registered proxy, a registered proxy with no L1 threshold, and a proxy
    whose recorded `threshold` no longer matches the value the code enforces.
    Returns a list of human-readable mismatches - empty means they agree.
    """
    proxies = {
        p["id"]: p for p in read_registry_file(registry_path).get("proxies", [])
    }
    expected = set(PROXY_THRESHOLDS)
    registered = set(proxies)
    problems: list[str] = []

    for missing in sorted(expected - registered):
        problems.append(f"L1 threshold '{missing}' is not registered as a proxy")
    for extra in sorted(registered - expected):
        problems.append(f"proxy '{extra}' has no matching L1 threshold")

    for pid in sorted(expected & registered):
        got = proxies[pid].get("threshold")
        if not _threshold_matches(got, PROXY_THRESHOLDS[pid]):
            problems.append(
                f"proxy '{pid}' threshold {got!r} does not match L1 value "
                f"{PROXY_THRESHOLDS[pid]!r}"
            )

    return problems
