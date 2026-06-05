"""Information expansion - the affirmative path (see docs/information-expansion.md).

The P-layers gate against misuse. This is the counterpart that lets knowledge
*grow*: `derive_provenance` mints a provenance block for a NEW work built on
cleared parent records. The new work

  - gets its own fresh record_id (its own identity and protection),
  - records derived_from lineage (the building-on is honest and traceable),
  - must acknowledge its parents via `attribution` (the protected avenue), and
  - inherits the most-restrictive access class of its inputs (you cannot strip
    protection by deriving, but you are free to add knowledge on top of it).

The result gates through P1 like any rightfully-sourced record. Building on
protected knowledge is admitted; what you build is itself protected.
"""

from __future__ import annotations

from datetime import datetime, timezone

from .p1_provenance import hmac_signature
from .provenance_store import StoredRecord

# Strictness order for most-restrictive-wins composition.
_ACCESS_ORDER = {"public": 0, "restricted": 1, "private": 2}


def derive_provenance(
    parents,
    *,
    record_id: str,
    source_id: str,
    integrity_digest: str,
    attribution,
    license: str = "proprietary",
    acquisition_method: str = "internal",
    authorization_ref: str = "n/a",
    consent_ref: str = "n/a",
    acquired_at: str | None = None,
    key: str | None = None,
) -> dict:
    """Build a provenance block for a new work derived from cleared parents.

    `parents` are provenance blocks or StoredRecords (assumed already cleared by
    P1). `attribution` is the acknowledgement of the prior work and is required
    whenever there are parents - you must name what you built on. Pass `key` to
    sign the block under the deriving source's authenticity scheme.
    """
    parent_blocks = [p.block if isinstance(p, StoredRecord) else p for p in parents]
    attribution = [attribution] if isinstance(attribution, str) else list(attribution)
    if parent_blocks and not attribution:
        raise ValueError(
            "a derived work must acknowledge the prior work it builds on (attribution)"
        )

    # Most-restrictive-wins: the derivative is at least as protected as its inputs.
    access = "public"
    for pb in parent_blocks:
        a = pb.get("access_class", "public")
        if _ACCESS_ORDER.get(a, 2) > _ACCESS_ORDER.get(access, 0):
            access = a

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
        "derived_from": [pb.get("record_id") for pb in parent_blocks],
        "attribution": attribution,
        "provenance_signature": "",
    }
    block["provenance_signature"] = hmac_signature(block, key) if key is not None else "sig:derived"
    return block
