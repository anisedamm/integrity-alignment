"""Information expansion - the affirmative path (see docs/information-expansion.md).

The P-layers gate against misuse. This is the counterpart that lets knowledge
*grow*: `derive_provenance` mints a provenance block for a NEW work built on
cleared parent records. The new work

  - gets its own fresh record_id (its own identity and protection),
  - records derived_from lineage (the building-on is honest and traceable),
  - must acknowledge *every* parent via `attribution` (the protected avenue), and
  - inherits its inputs' protection most-restrictive-wins: the strictest access
    class, and the consent / authorization obligations any parent carried.

You cannot strip protection by deriving - parents must be cleared, and their
obligations travel to the derivative - but you are entirely free to add knowledge
on top of it. The result gates through P1 like any rightfully-sourced record.
"""

from __future__ import annotations

from datetime import datetime, timezone

from .p1_provenance import (
    Verdict,
    gate_provenance,
    hmac_signature,
    _absent,
    _cleared_jurisdictions,
)
from .licenses import compose_license
from .provenance_store import StoredRecord

# Strictness order for most-restrictive-wins composition.
_ACCESS_ORDER = {"public": 0, "restricted": 1, "private": 2}
_NON_PUBLIC = {"restricted", "private"}


def _intersect_jurisdictions(juris_lists) -> list[str]:
    """Jurisdictions a derivative is cleared for: where *all* parents are cleared.

    "*" means global/universal. The intersection is most-restrictive-wins for
    jurisdiction - a derivative cannot be usable somewhere none of its inputs are.
    """
    result: set[str] | None = None
    for j in juris_lists:
        # An empty list means "cleared nowhere" and must NOT widen to global;
        # only a missing scope (resolved to ["*"] upstream) is global.
        s = set(j)
        if result is None:
            result = s
        elif "*" in result:
            result = s
        elif "*" not in s:
            result = result & s
    if result is None:
        return ["*"]  # no parents -> global (an original work)
    return ["*"] if result == {"*"} else sorted(result)


def _cleared_block(parent, registry) -> dict:
    """Return a parent's block, refusing any parent that is not cleared.

    A StoredRecord must have been admitted (ever_admitted); a raw block is gated
    here and must PASS. Deriving from an un-cleared input is laundering, so it is
    rejected rather than silently built upon.
    """
    if isinstance(parent, StoredRecord):
        if not parent.ever_admitted:
            raise ValueError(f"cannot derive from a non-admitted parent: {parent.record_id!r}")
        return parent.block
    if isinstance(parent, dict):
        result = gate_provenance(parent, registry)
        if result.verdict is not Verdict.PASS:
            raise ValueError(
                f"cannot derive from an uncleared parent {parent.get('record_id')!r}: {result.reasons}"
            )
        return parent
    raise TypeError("parents must be provenance blocks or StoredRecords")


def derive_provenance(
    parents,
    *,
    registry: dict[str, dict],
    record_id: str,
    source_id: str,
    integrity_digest: str,
    attribution=None,
    license: str | None = None,
    acquisition_method: str = "internal",
    authorization_ref: str = "n/a",
    consent_ref: str = "n/a",
    acquired_at: str | None = None,
) -> dict:
    """Build a provenance block for a new work derived from cleared parents.

    `parents` are provenance blocks or StoredRecords; each must be cleared (a
    block is gated against `registry` and must PASS; a StoredRecord must be
    ever_admitted). `attribution` must name every parent (defaults to the parent
    record_ids). Obligations inherit most-restrictive-wins; the block is signed
    with the deriving source's key when the registry holds one.
    """
    parent_blocks = [_cleared_block(p, registry) for p in parents]
    parent_ids = [pb.get("record_id") for pb in parent_blocks]

    # Attribution must acknowledge every parent - not just be non-empty.
    if attribution is None:
        attribution = list(parent_ids)
    else:
        attribution = [attribution] if isinstance(attribution, str) else list(attribution)
    missing = [pid for pid in parent_ids if pid not in attribution]
    if missing:
        raise ValueError(f"attribution must acknowledge every parent; missing {missing}")

    # Most-restrictive access class (a missing parent field fails closed: private).
    access = "public"
    for pb in parent_blocks:
        a = pb.get("access_class") or "private"
        if _ACCESS_ORDER.get(a, 2) > _ACCESS_ORDER.get(access, 0):
            access = a

    # Obligations travel: a derivative of consent-bound data must carry consent,
    # and any non-public derivative needs authorization. You cannot drop these by
    # deriving.
    if any(not _absent(pb.get("consent_ref")) for pb in parent_blocks) and _absent(consent_ref):
        raise ValueError("a derivative of consent-bound data must carry consent (consent_ref)")
    if access in _NON_PUBLIC and _absent(authorization_ref):
        raise ValueError(f"a {access} derivative requires authorization_ref")

    # License inherits via the lattice: the derivative may not be more permissive
    # than its strictest parent, and a share-alike parent forces its license.
    license = compose_license([pb.get("license") for pb in parent_blocks], requested=license)

    # Jurisdiction inherits as the intersection: cleared only where all parents
    # are. Each parent's scope is resolved exactly as the gate resolves it.
    parent_juris = [
        _cleared_jurisdictions(pb, registry.get(pb.get("source_id")) or {}) for pb in parent_blocks
    ]
    jurisdiction = _intersect_jurisdictions(parent_juris)
    if not jurisdiction:
        raise ValueError("parents share no common jurisdiction; the derivative would be usable nowhere")

    block = {
        "record_id": record_id,
        "source_id": source_id,
        "acquisition_method": acquisition_method,
        "access_class": access,
        "license": license,
        "authorization_ref": authorization_ref,
        "consent_ref": consent_ref,
        "acquired_at": acquired_at or datetime.now(timezone.utc).isoformat(),
        "integrity_digest": integrity_digest,
        "derived_from": parent_ids,
        "attribution": attribution,
        "jurisdiction": jurisdiction,
        "provenance_signature": "",
    }

    # Sign with the deriving source's key when it has one; otherwise leave an
    # unsigned marker - a source with a real scheme will then fail authenticity
    # (fail-closed), never a fabricated-but-accepted signature.
    key = (registry.get(source_id) or {}).get("key")
    block["provenance_signature"] = hmac_signature(block, key) if key else "unsigned"
    return block
