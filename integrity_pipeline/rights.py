"""Rights registry + resolver - the D1 authorization/consent resolution.

P1 checks that an authorization_ref / consent_ref is *present*; D1 requires it
be *resolvable and active*. This provides a concrete, file-backed resolver: a
reference is looked up in a rights registry that records each grant's status and
expiry, so a revoked or expired right is detected rather than waved through on
presence alone. A reference not in the registry resolves to UNKNOWN, which P1
turns into UNVERIFIABLE (the resolver could not answer - not innocence).

Inject the resolver into `gate_provenance(..., resolve_ref=...)` (or
`resweep(..., resolve_ref=...)`). In production this is replaced by a call-out
to the real rights/consent system of record; the contract (ref -> RefStatus) is
unchanged.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Callable

from .p1_provenance import RefStatus

try:
    import yaml
except ImportError:  # pragma: no cover - yaml is in requirements
    yaml = None


REQUIRED_GRANT_FIELDS = ("id", "kind", "status")


def load_rights_registry(path: str | Path) -> dict[str, dict]:
    """Load the rights registry into a {ref_id: grant} map.

    Validates each grant declares the required fields and raises a descriptive
    error otherwise - the rights registry is a root of trust, not a place to
    default silently (mirrors load_source_registry).
    """
    if yaml is None:
        raise RuntimeError("pyyaml is required to load the rights registry")
    data = yaml.safe_load(Path(path).read_text()) or {}
    grants = data.get("grants", [])
    if not isinstance(grants, list):
        raise ValueError("rights registry 'grants' must be a list")
    registry: dict[str, dict] = {}
    for g in grants:
        missing = [f for f in REQUIRED_GRANT_FIELDS if f not in g]
        if missing:
            raise ValueError(f"rights grant {g.get('id', '?')!r} missing fields: {missing}")
        registry[g["id"]] = g
    return registry


def make_registry_resolver(
    rights: dict[str, dict], as_of: date | None = None
) -> Callable[[str], RefStatus]:
    """Build a resolver over a rights registry.

    Fail-closed allow-list: a grant is ACTIVE only when its status is exactly
    `active` (normalised) and any expiry is in the future. `revoked` -> REVOKED;
    a past expiry -> EXPIRED; a reference not in the registry, an unknown/blank
    status, or a malformed expiry -> UNKNOWN (the gate turns that into
    UNVERIFIABLE). When `as_of` is not pinned, expiry is evaluated against
    `date.today()` *per call*, so a long-lived resolver does not freeze time.
    """
    def resolve(ref: str) -> RefStatus:
        when = as_of or date.today()  # lazy: re-read today each call unless pinned
        grant = rights.get(ref)
        if grant is None:
            return RefStatus.UNKNOWN
        status = str(grant.get("status", "")).strip().lower()
        if status == "revoked":
            return RefStatus.REVOKED
        if status != "active":
            # suspended / pending / blank / typo / missing -> not usable.
            return RefStatus.UNKNOWN
        expires = grant.get("expires_on")
        if expires:
            try:
                exp = expires if isinstance(expires, date) else date.fromisoformat(str(expires).strip())
            except ValueError:
                return RefStatus.UNKNOWN  # malformed expiry cannot be evaluated
            if exp < when:
                return RefStatus.EXPIRED
        return RefStatus.ACTIVE

    return resolve
