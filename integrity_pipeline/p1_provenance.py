"""P1 - Provenance Gate: the R2 (provenance & rights) analogue of L1.

A blocking gate that runs *before* L1 (no point checking the integrity of data
we have no right to use). It answers one question per record - "may we use
this?" - but with **three** outcomes, not two, because the whole point of
provenance is that *missing provenance is not innocence*:

  PASS          provenance present and well-formed, source trusted & active,
                method permitted, license/consent satisfied, origin authentic
  BLOCKED       affirmatively disallowed (untrusted/revoked source, disallowed
                method, non-public source without authorization, missing
                consent, authenticity failure, or an access-class claim that
                contradicts the registry)
  UNVERIFIABLE  required provenance is missing or malformed - the question
                cannot be answered, so the record is quarantined, never passed

Design notes (see docs/p1-provenance-gate.md):
  - `gate_provenance` is a **pure function of (block, registry)**. Re-running it
    after the registry changes (a source revoked, a review lapsed) re-gates
    records already admitted - this is the re-gating spine, not a one-shot.
  - Authenticity binds the *origin claims*, not just the content. The default
    verifier computes an HMAC over (record_id, source_id, access_class,
    authorization_ref, integrity_digest) under the source's key, so tampering
    with the claimed origin OR the content invalidates the signature and a
    forged origin is detected. Limitation: HMAC uses a shared secret held in the
    registry - adequate for tamper-evidence/authenticity given key secrecy, but
    a real deployment should prefer public-key signatures (non-repudiation) and
    managed keys; inject your own `verify_signature` to do so.
  - Provenance attaches at source/batch granularity (rows inherit), but
    `record_id` is per-record so identity survives for later re-gating and for
    joining a rights event back to the record.
  - Authorization/consent are currently checked for *presence* only; the D1
    resolver call-out (active/revoked/expired/unknown) is future work - until
    then a present-but-stale reference is not detected. This is a known gap.
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Callable

try:
    import yaml
except ImportError:  # pragma: no cover - yaml is in requirements
    yaml = None


class Verdict(str, Enum):
    PASS = "pass"
    BLOCKED = "blocked"
    UNVERIFIABLE = "unverifiable"


# Fields every provenance block must carry, as non-empty strings. Their absence
# or malformation cannot be evaluated, so it yields UNVERIFIABLE, never a pass.
REQUIRED_FIELDS = (
    "record_id",
    "source_id",
    "acquisition_method",
    "access_class",
    "license",
    "acquired_at",
    "integrity_digest",
    "provenance_signature",
)

# Fields the provenance signature binds: origin claims + identity + content.
BOUND_FIELDS = (
    "record_id",
    "source_id",
    "access_class",
    "authorization_ref",
    "integrity_digest",
)

# Registry entries must declare these, or the registry is malformed (fail loud
# at load - the registry is the root of trust, not a place to default silently).
REQUIRED_SOURCE_FIELDS = (
    "id",
    "access_class",
    "permitted_methods",
    "permitted_licenses",
    "requires_consent",
    "authenticity_scheme",
    "status",
)

ACCESS_CLASSES = {"public", "restricted", "private"}
NON_PUBLIC = {"restricted", "private"}
# Strings that count as "no real value" for a reference/required field.
_ABSENT_STRINGS = {"", "n/a", "na", "none", "null"}


def _absent(value) -> bool:
    """True when a value conveys no real content (None or a placeholder string)."""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip().lower() in _ABSENT_STRINGS
    return False  # any other present, non-placeholder value counts as present


def _parse_iso(value: str) -> bool:
    try:
        datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def normalize_jurisdictions(value) -> list[str]:
    """Coerce a jurisdiction value to a normalised list of region codes.

    A bare string is one code (not exploded into characters); codes are
    upper-cased and stripped so 'us' matches 'US'. A non-iterable is coerced to a
    single code rather than crashing.
    """
    items = value if isinstance(value, (list, tuple, set)) else [value]
    return [str(x).strip().upper() for x in items]


def _cleared_jurisdictions(block: dict, src: dict) -> list[str]:
    """Where a record is cleared: the block's jurisdiction if present (even if
    empty = nowhere), else the source's, else ['*'] (global)."""
    if isinstance(block, dict) and "jurisdiction" in block and block["jurisdiction"] is not None:
        return normalize_jurisdictions(block["jurisdiction"])
    return normalize_jurisdictions(src.get("jurisdictions") or ["*"])


@dataclass
class ProvenanceResult:
    """The P1 verdict for one record, plus the reasons behind it."""

    record_id: str | None
    verdict: Verdict
    reasons: list[str] = field(default_factory=list)
    jurisdictions: list[str] | None = None  # where this record is cleared (None = not evaluated)

    @property
    def passed(self) -> bool:
        return self.verdict is Verdict.PASS


def hmac_signature(block: dict, key: str) -> str:
    """The expected signature binding a block's origin claims under `key`."""
    message = "|".join(str(block.get(f, "")) for f in BOUND_FIELDS)
    digest = hmac.new(str(key).encode(), message.encode(), hashlib.sha256).hexdigest()
    return f"hmac-sha256:{digest}"


def default_verify_signature(block: dict, source_entry: dict) -> bool | None:
    """Authenticity check over the signed provenance block.

    Returns True (verified), False (failed/forged), or None (the source offers
    no scheme -> unverified). Fail-closed: an unknown scheme, or an HMAC scheme
    with no key, returns False rather than admitting an unverifiable origin.
    Replace via the `verify_signature` parameter to use real signatures/keys.
    """
    scheme = str(source_entry.get("authenticity_scheme") or "").strip().lower()
    if scheme in ("", "none"):
        return None
    if scheme == "hmac-sha256":
        key = source_entry.get("key")
        if not key:
            return False
        provided = str(block.get("provenance_signature", ""))
        return hmac.compare_digest(provided, hmac_signature(block, key))
    return False  # unknown scheme -> cannot verify -> fail closed


class RefStatus(str, Enum):
    ACTIVE = "active"
    REVOKED = "revoked"
    EXPIRED = "expired"
    UNKNOWN = "unknown"


def default_resolve_ref(ref: str) -> RefStatus:
    """Stub resolver: treats any present reference as active.

    A real deployment injects a resolver backed by its rights/consent system
    (see integrity_pipeline.rights.make_registry_resolver) so that revoked or
    expired references are actually detected. Until then this is presence-only:
    a stale authorization that is merely *present* is not caught.
    """
    return RefStatus.ACTIVE


def _classify_ref(
    kind: str,
    ref: object,
    resolve_ref: "Callable[[str], RefStatus]",
    blocked: list[str],
    unverifiable: list[str],
) -> None:
    """Resolve a reference and route it: revoked/expired -> blocked, anything
    not explicitly ACTIVE -> unverifiable (the resolver could not vouch for it;
    that is not innocence). Only an exact ACTIVE admits the reference."""
    if not isinstance(ref, str):
        unverifiable.append(f"{kind} reference is not a string")
        return
    status = resolve_ref(ref.strip())
    if status in (RefStatus.REVOKED, RefStatus.EXPIRED):
        blocked.append(f"{kind} {ref!r} is {status.value}")
    elif status is RefStatus.ACTIVE:
        return  # the only admitting outcome
    else:  # UNKNOWN, None, or any unrecognised status -> fail closed
        unverifiable.append(f"{kind} {ref!r} could not be resolved")


def load_source_registry(path: str | Path) -> dict[str, dict]:
    """Load the trusted-source registry into a {source_id: entry} map.

    Validates that every entry declares the required trust fields; a malformed
    registry is a configuration error (the root of trust must not default to a
    permissive value silently), so it raises rather than failing open.
    """
    if yaml is None:
        raise RuntimeError("pyyaml is required to load the source registry")
    data = yaml.safe_load(Path(path).read_text()) or {}
    registry: dict[str, dict] = {}
    for entry in data.get("sources", []):
        missing = [f for f in REQUIRED_SOURCE_FIELDS if f not in entry]
        if missing:
            raise ValueError(
                f"trusted-source entry {entry.get('id', '?')!r} missing fields: {missing}"
            )
        registry[entry["id"]] = entry
    return registry


def gate_provenance(
    block: dict,
    registry: dict[str, dict],
    verify_signature: Callable[[dict, dict], "bool | None"] = default_verify_signature,
    resolve_ref: Callable[[str], RefStatus] = default_resolve_ref,
    use_jurisdiction: str | None = None,
) -> ProvenanceResult:
    """Gate one provenance block against the trusted-source registry.

    Pure: the verdict depends only on the block, the registry, and the injected
    verifier/resolver, so re-running after any of them changes re-gates the
    record. `resolve_ref` turns a present authorization/consent reference into a
    status (active/revoked/expired/unknown); the default treats any present ref
    as active (presence-only) - inject a real resolver to detect stale grants.

    A record is cleared only for the jurisdictions its rights cover (the block's
    `jurisdiction`, else the source's `jurisdictions`, else ["*"] = global). The
    result carries those, so a PASS is scoped rather than a dishonest global
    green; passing `use_jurisdiction` blocks use outside that scope.
    """
    # 0. The block must be a mapping at all.
    if not isinstance(block, dict):
        return ProvenanceResult(None, Verdict.UNVERIFIABLE, ["provenance block is not a mapping"])

    record_id = block.get("record_id")
    record_id = record_id if isinstance(record_id, str) else None

    # 1. Completeness & well-formedness - unevaluable provenance is UNVERIFIABLE.
    malformed: list[str] = []
    for f in REQUIRED_FIELDS:
        v = block.get(f)
        if _absent(v):
            malformed.append(f"{f} missing")
        elif not isinstance(v, str):
            malformed.append(f"{f} not a string")
    if malformed:
        return ProvenanceResult(record_id, Verdict.UNVERIFIABLE, [f"incomplete provenance: {malformed}"])

    if block["access_class"] not in ACCESS_CLASSES:
        return ProvenanceResult(
            record_id, Verdict.UNVERIFIABLE, [f"malformed access_class: {block['access_class']!r}"]
        )
    _algo, _, _hexpart = block["integrity_digest"].partition(":")
    if not _algo or not _hexpart:
        return ProvenanceResult(
            record_id, Verdict.UNVERIFIABLE, ["malformed integrity_digest (expected algo:hash)"]
        )
    if not _parse_iso(block["acquired_at"]):
        return ProvenanceResult(
            record_id, Verdict.UNVERIFIABLE, [f"malformed acquired_at: {block['acquired_at']!r}"]
        )

    access = block["access_class"]

    # 2. Source must resolve - an unknown source is affirmatively disallowed.
    src = registry.get(block["source_id"])
    if src is None:
        return ProvenanceResult(record_id, Verdict.BLOCKED, [f"unknown source: {block['source_id']!r}"])

    # The jurisdictions this record is cleared for (block overrides source).
    cleared = _cleared_jurisdictions(block, src)

    # Collect disqualifying (BLOCKED) and unanswerable (UNVERIFIABLE) reasons.
    blocked: list[str] = []
    unverifiable: list[str] = []

    if src.get("status") != "active":
        blocked.append(f"source not active (status={src.get('status')!r})")

    if use_jurisdiction is not None:
        uj = str(use_jurisdiction).strip().upper()
        if "*" not in cleared and uj not in cleared:
            blocked.append(f"not cleared for use in jurisdiction {uj!r} (cleared: {cleared})")

    if src.get("access_class") != access:
        blocked.append(f"access_class claim {access!r} != registry {src.get('access_class')!r}")

    # Non-public sources need an authorization that is present AND resolves active.
    if access in NON_PUBLIC:
        auth = block.get("authorization_ref")
        if _absent(auth):
            blocked.append(f"{access} source used without authorization_ref")
        else:
            _classify_ref("authorization", auth, resolve_ref, blocked, unverifiable)

    if block["acquisition_method"] not in src.get("permitted_methods", []):
        blocked.append(f"acquisition_method {block['acquisition_method']!r} not permitted for source")

    if str(block["license"]).strip().lower() == "none" or block["license"] not in src.get(
        "permitted_licenses", []
    ):
        blocked.append(f"license {block['license']!r} not permitted for source")

    # Consent, when required, must be present AND resolve active.
    if src.get("requires_consent"):
        consent = block.get("consent_ref")
        if _absent(consent):
            blocked.append("consent required but consent_ref absent")
        else:
            _classify_ref("consent", consent, resolve_ref, blocked, unverifiable)

    verified = verify_signature(block, src)
    if verified is False:
        blocked.append("authenticity verification failed")
    elif verified is None and access in NON_PUBLIC:
        # An unverifiable origin is tolerable for public data, not for
        # restricted/private content where the cost of a forged origin is high.
        blocked.append(f"{access} source requires verified authenticity (none offered)")

    # BLOCKED (affirmatively disallowed) outranks UNVERIFIABLE (unanswerable).
    if blocked:
        return ProvenanceResult(record_id, Verdict.BLOCKED, blocked + unverifiable, cleared)
    if unverifiable:
        return ProvenanceResult(record_id, Verdict.UNVERIFIABLE, unverifiable, cleared)
    return ProvenanceResult(record_id, Verdict.PASS, [], cleared)


@dataclass
class BatchProvenanceReport:
    """The P1 outcome for a batch of records."""

    results: list[ProvenanceResult] = field(default_factory=list)

    def _of(self, verdict: Verdict) -> list[ProvenanceResult]:
        return [r for r in self.results if r.verdict is verdict]

    @property
    def passed(self) -> list[ProvenanceResult]:
        return self._of(Verdict.PASS)

    @property
    def blocked(self) -> list[ProvenanceResult]:
        return self._of(Verdict.BLOCKED)

    @property
    def unverifiable(self) -> list[ProvenanceResult]:
        return self._of(Verdict.UNVERIFIABLE)

    @property
    def admits_all(self) -> bool:
        # An empty batch admits nothing; "admit all" of nothing is not a green
        # light, so it is False - never a silent pass on no input.
        return bool(self.results) and all(r.passed for r in self.results)

    @property
    def headline(self) -> str:
        return (
            f"P1: {len(self.passed)} admitted, {len(self.blocked)} blocked, "
            f"{len(self.unverifiable)} unverifiable"
        )


def gate_batch(
    blocks: list[dict],
    registry: dict[str, dict],
    verify_signature: Callable[[dict, dict], "bool | None"] = default_verify_signature,
    resolve_ref: Callable[[str], RefStatus] = default_resolve_ref,
    use_jurisdiction: str | None = None,
) -> BatchProvenanceReport:
    """Gate a batch of provenance blocks; admits none silently, isolates errors.

    A malformed element cannot abort the batch: any unexpected error gating one
    record is contained and recorded as UNVERIFIABLE for that record alone.
    """
    results: list[ProvenanceResult] = []
    for b in blocks:
        try:
            results.append(gate_provenance(b, registry, verify_signature, resolve_ref, use_jurisdiction))
        except Exception as exc:  # defensive: one bad record never sinks the batch
            rid = b.get("record_id") if isinstance(b, dict) else None
            results.append(
                ProvenanceResult(
                    rid if isinstance(rid, str) else None,
                    Verdict.UNVERIFIABLE,
                    [f"provenance could not be evaluated: {type(exc).__name__}"],
                )
            )
    return BatchProvenanceReport(results)
