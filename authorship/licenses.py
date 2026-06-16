"""Licenses: the rights axis - what a work may be used for, enforced on derivation.

Authorship answers "whose is it?"; a license answers "what may others do with
it?". The two are independent: you can own something and license it liberally, or
hold it all-rights-reserved. This module makes the license a first-class field on
every imprint and enforces one rule on derivation, so the rights cannot be
laundered away by building on top:

    a derivative may not be more permissive than its strictest parent.

The mechanism is a small, explicit **restrictiveness lattice**. Three principles,
each chosen to fail safe:

  * **Unknown is most-restrictive.** A license we do not recognise is never
    silently relaxed - it ranks above everything known, so a derivative must
    carry at least it.
  * **Share-alike propagates.** A copyleft parent (CC-BY-SA, GPL, ...) forces its
    own license onto the derivative; two *different* copyleft terms are a conflict,
    surfaced rather than silently picked.
  * **Otherwise the strictest parent wins.** The composed license is the most
    restrictive among the parents.

Pure standard library.
"""

from __future__ import annotations

# Restrictiveness rank: lower = more permissive. Unknown licenses sort highest.
_RANK: dict[str, int] = {
    "CC0": 0,
    "PUBLIC-DOMAIN": 0,
    "MIT": 1,
    "BSD": 1,
    "APACHE-2.0": 1,
    "CC-BY": 1,
    "MPL-2.0": 2,
    "CC-BY-SA": 2,
    "GPL-3.0": 3,
    "AGPL-3.0": 3,
    "CC-BY-NC": 4,
    "CC-BY-ND": 4,
    "PROPRIETARY": 5,
    "ALL-RIGHTS-RESERVED": 5,
}
UNKNOWN_RANK = 99

# Copyleft licenses whose terms must propagate to derivatives.
SHARE_ALIKE = {"CC-BY-SA", "GPL-3.0", "AGPL-3.0", "MPL-2.0"}

_ALIASES = {
    "PUBLICDOMAIN": "PUBLIC-DOMAIN",
    "APACHE": "APACHE-2.0",
    "APACHE2": "APACHE-2.0",
    "GPL": "GPL-3.0",
    "GPLV3": "GPL-3.0",
    "AGPL": "AGPL-3.0",
    "MPL": "MPL-2.0",
    "CCBY": "CC-BY",
    "CCBYSA": "CC-BY-SA",
    "ALLRIGHTSRESERVED": "ALL-RIGHTS-RESERVED",
    "ARR": "ALL-RIGHTS-RESERVED",
}


def normalize_license(value: str) -> str:
    """Canonicalise a license string (uppercase, trimmed, common aliases)."""
    s = value.strip().upper().replace("_", "-").replace(" ", "-")
    return _ALIASES.get(s.replace("-", ""), s)


def is_known(value: str) -> bool:
    return normalize_license(value) in _RANK


def _rank(value: str) -> int:
    return _RANK.get(normalize_license(value), UNKNOWN_RANK)


def at_least_as_restrictive(child: str, parent: str) -> bool:
    """True iff `child` is no more permissive than `parent`."""
    return _rank(child) >= _rank(parent)


def compose_license(licenses) -> str | None:
    """The license a derivative of these parents must carry.

    Returns None when no parent declares a license (nothing to enforce). Raises
    ValueError on an irreconcilable conflict (two different copyleft terms, or a
    copyleft term beneath a strictly more restrictive one).
    """
    norm = [normalize_license(l) for l in licenses if l]
    if not norm:
        return None

    strictest = max(norm, key=_rank)
    share = {l for l in norm if l in SHARE_ALIKE}
    if len(share) > 1:
        raise ValueError(f"incompatible share-alike licenses: {sorted(share)}")
    if share:
        sa = next(iter(share))
        if _rank(strictest) > _rank(sa) and strictest != sa:
            raise ValueError(f"share-alike {sa} conflicts with stricter {strictest}")
        return sa
    return strictest
