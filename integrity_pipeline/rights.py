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


def load_rights_registry(path: str | Path) -> dict[str, dict]:
    """Load the rights registry into a {ref_id: grant} map."""
    if yaml is None:
        raise RuntimeError("pyyaml is required to load the rights registry")
    data = yaml.safe_load(Path(path).read_text()) or {}
    return {g["id"]: g for g in data.get("grants", [])}


def make_registry_resolver(
    rights: dict[str, dict], as_of: date | None = None
) -> Callable[[str], RefStatus]:
    """Build a resolver over a rights registry, evaluated as of `as_of` (today).

    revoked status -> REVOKED; an expiry in the past -> EXPIRED; a reference not
    in the registry -> UNKNOWN; otherwise ACTIVE. Pure in (rights, as_of), so a
    re-gating sweep with a fresh resolver re-evaluates grants over time.
    """
    when = as_of or date.today()

    def resolve(ref: str) -> RefStatus:
        grant = rights.get(ref)
        if grant is None:
            return RefStatus.UNKNOWN
        if grant.get("status") == "revoked":
            return RefStatus.REVOKED
        expires = grant.get("expires_on")
        if expires:
            exp = expires if isinstance(expires, date) else date.fromisoformat(str(expires))
            if exp < when:
                return RefStatus.EXPIRED
        return RefStatus.ACTIVE

    return resolve
