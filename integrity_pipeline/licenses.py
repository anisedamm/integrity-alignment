"""A small license lattice for derivation (see docs/information-expansion.md).

Most-restrictive-wins applies to licenses too: a derivative may not be *more
permissive* than the strictest input it was built on, and a share-alike input
forces the derivative to keep that same license. This is a deliberately small,
explicit lattice - not a general legal engine - covering the licenses the
registries use; unknown licenses are treated as maximally restrictive so they
never silently relax an obligation.
"""

from __future__ import annotations

# Restrictiveness rank (higher = more restrictive). Unknown -> _MAX_RANK.
LICENSE_RANK = {
    "public-domain": 0,
    "CC-BY-4.0": 1,
    "CC-BY-SA-4.0": 2,
    "proprietary": 3,
}
_MAX_RANK = max(LICENSE_RANK.values()) + 1

# Licenses that require a derivative to carry the *same* license.
SHARE_ALIKE = {"CC-BY-SA-4.0"}


def _rank(license: str) -> int:
    return LICENSE_RANK.get(license, _MAX_RANK)


def compose_license(parent_licenses, requested: str | None = None) -> str:
    """The license a derivative must carry, given its parents.

    - A share-alike parent forces the derivative to keep that license (and two
      conflicting share-alike parents are incompatible).
    - Otherwise the derivative must be at least as restrictive as the strictest
      parent; a `requested` license more permissive than that is refused.
    - With no `requested`, the strictest parent license is inherited (or
      "proprietary" when there are no parents).
    """
    parents = [l for l in parent_licenses if l]

    share_alike = {l for l in parents if l in SHARE_ALIKE}
    if len(share_alike) > 1:
        raise ValueError(f"incompatible share-alike licenses among parents: {sorted(share_alike)}")
    if share_alike:
        required = next(iter(share_alike))
        if requested is not None and requested != required:
            raise ValueError(f"share-alike requires the derivative keep {required!r}")
        return required

    if not parents:
        return requested or "proprietary"

    top_rank = max(_rank(l) for l in parents)
    strictest = {l for l in parents if _rank(l) == top_rank}
    if len(strictest) > 1:
        # Distinct licenses tie at the strictest level (only possible for unknown
        # licenses) - refuse rather than pick one by input order.
        raise ValueError(f"conflicting licenses at the strictest level: {sorted(strictest)}")
    strictest_license = next(iter(strictest))
    if requested is None:
        return strictest_license
    if _rank(requested) < top_rank:
        raise ValueError(
            f"derivative license {requested!r} is more permissive than its strictest "
            f"parent {strictest_license!r}"
        )
    return requested
