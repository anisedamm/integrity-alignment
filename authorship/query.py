"""Query: find records in a growing ledger by any attribute.

As a record grows, you need to navigate it: every imprint by an author, every
mirror-sourced piece, every image, every transcript of an element. `query_records`
filters by any combination of fields (None means "don't care"), returning the
matching records in ledger order. Read-only. Pure standard library.
"""

from __future__ import annotations

from .ledger import AuthorshipRecord, Ledger
from .licenses import normalize_license


def query_records(
    ledger: Ledger,
    *,
    author: str | None = None,
    source: str | None = None,
    kind: str | None = None,
    info_type: str | None = None,
    element: str | None = None,
    license: str | None = None,
    signed: bool | None = None,
    id_contains: str | None = None,
) -> list[AuthorshipRecord]:
    """Return records matching every provided filter (None = unfiltered)."""
    want_license = normalize_license(license) if license else None
    out: list[AuthorshipRecord] = []
    for r in ledger.records:
        if author is not None and r.author != author:
            continue
        if source is not None and r.source != source:
            continue
        if kind is not None and r.kind != kind:
            continue
        if info_type is not None and r.info_type != info_type:
            continue
        if element is not None and r.element != element:
            continue
        if want_license is not None and (r.license or None) != want_license:
            continue
        if signed is not None and bool(r.author_signature) != signed:
            continue
        if id_contains is not None and id_contains not in r.id:
            continue
        out.append(r)
    return out
