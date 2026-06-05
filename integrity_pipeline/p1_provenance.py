"""P1 - Provenance Gate: the R2 (provenance & rights) analogue of L1.

A blocking gate that runs *before* L1 (no point checking the integrity of data
we have no right to use). It answers one question per record - "may we use
this?" - but with **three** outcomes, not two, because the whole point of
provenance is that *missing provenance is not innocence*:

  PASS          provenance present, source trusted & active, method permitted,
                license/consent satisfied, origin authentic
  BLOCKED       affirmatively disallowed (untrusted/revoked source, disallowed
                method, non-public source without authorization, missing
                consent, authenticity failure, or an internally contradictory
                block)
  UNVERIFIABLE  required provenance is missing/malformed - the question cannot
                be answered, so the record is quarantined, never passed

Design notes (see docs/p1-provenance-gate.md):
  - `gate_provenance` is a **pure function of (block, registry)**. Re-running it
    after the registry changes (a source revoked, a review lapsed) re-gates
    records already admitted - this is the re-gating spine, not a one-shot.
  - Authenticity binds the *origin claims*, not just the content: the
    `provenance_signature` covers source_id/access_class/record_id + the content
    digest, so a forged origin is detectable. Real signature/HMAC schemes plug
    in via `verify_signature`; the default is a placeholder.
  - Provenance attaches at source/batch granularity (rows inherit), but
    `record_id` is per-record so identity survives for later re-gating and for
    joining a rights event back to the record.
"""

from __future__ import annotations

from dataclasses import dataclass, field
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


# Fields every provenance block must carry. Their absence cannot be evaluated,
# so a missing one yields UNVERIFIABLE, never a silent pass.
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

ACCESS_CLASSES = {"public", "restricted", "private"}
NON_PUBLIC = {"restricted", "private"}
_ABSENT = {None, "", "n/a"}


@dataclass
class ProvenanceResult:
    """The P1 verdict for one record, plus the reasons behind it."""

    record_id: str | None
    verdict: Verdict
    reasons: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.verdict is Verdict.PASS


def default_verify_signature(block: dict, scheme: str | None) -> bool | None:
    """Placeholder authenticity check over the signed provenance block.

    Returns True (verified), False (failed), or None (no scheme -> unverified).
    Real cryptographic schemes (signature/HMAC) replace this; it is injected so
    the gate logic stays testable without keys. The convention used here: a
    scheme of `none` means the source offers no authenticity (None); otherwise
    the block's `provenance_signature` is treated as valid unless it is the
    sentinel "INVALID".
    """
    if scheme in (None, "", "none"):
        return None
    sig = block.get("provenance_signature")
    return bool(sig) and sig != "INVALID"


def load_source_registry(path: str | Path) -> dict[str, dict]:
    """Load the trusted-source registry into a {source_id: entry} map."""
    if yaml is None:
        raise RuntimeError("pyyaml is required to load the source registry")
    data = yaml.safe_load(Path(path).read_text()) or {}
    return {s["id"]: s for s in data.get("sources", [])}


def gate_provenance(
    block: dict,
    registry: dict[str, dict],
    verify_signature: Callable[[dict, "str | None"], "bool | None"] = default_verify_signature,
) -> ProvenanceResult:
    """Gate one provenance block against the trusted-source registry.

    Pure: the verdict depends only on the block and the registry passed in, so
    re-running after the registry changes re-gates the record.
    """
    record_id = block.get("record_id")

    # 1. Completeness - unanswerable provenance is UNVERIFIABLE, not a pass.
    missing = [f for f in REQUIRED_FIELDS if block.get(f) in _ABSENT]
    if missing:
        return ProvenanceResult(
            record_id, Verdict.UNVERIFIABLE, [f"incomplete provenance: missing {missing}"]
        )

    # 2. Malformed access_class is also unevaluable.
    access = block["access_class"]
    if access not in ACCESS_CLASSES:
        return ProvenanceResult(
            record_id, Verdict.UNVERIFIABLE, [f"malformed access_class: {access!r}"]
        )

    # 3. Source must resolve - an unknown source is affirmatively disallowed.
    src = registry.get(block["source_id"])
    if src is None:
        return ProvenanceResult(
            record_id, Verdict.BLOCKED, [f"unknown source: {block['source_id']!r}"]
        )

    # From here, collect every disqualifying reason; any -> BLOCKED.
    reasons: list[str] = []

    if src.get("status") != "active":
        reasons.append(f"source not active (status={src.get('status')!r})")

    if src.get("access_class") != access:
        reasons.append(
            f"access_class claim {access!r} != registry {src.get('access_class')!r}"
        )

    if access in NON_PUBLIC and block.get("authorization_ref") in _ABSENT:
        reasons.append(f"{access} source used without authorization_ref")

    if block["acquisition_method"] not in src.get("permitted_methods", []):
        reasons.append(
            f"acquisition_method {block['acquisition_method']!r} not permitted for source"
        )

    if block["license"] == "none" or block["license"] not in src.get("permitted_licenses", []):
        reasons.append(f"license {block['license']!r} not permitted for source")

    if src.get("requires_consent") and block.get("consent_ref") in _ABSENT:
        reasons.append("consent required but consent_ref absent")

    verified = verify_signature(block, src.get("authenticity_scheme"))
    if verified is False:
        reasons.append("authenticity verification failed")
    elif verified is None and access in NON_PUBLIC:
        # An unverifiable origin is tolerable for public data, not for
        # restricted/private content where the cost of a forged origin is high.
        reasons.append(f"{access} source requires verified authenticity (none offered)")

    verdict = Verdict.BLOCKED if reasons else Verdict.PASS
    return ProvenanceResult(record_id, verdict, reasons)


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
        return all(r.passed for r in self.results)

    @property
    def headline(self) -> str:
        return (
            f"P1: {len(self.passed)} admitted, {len(self.blocked)} blocked, "
            f"{len(self.unverifiable)} unverifiable"
        )


def gate_batch(
    blocks: list[dict],
    registry: dict[str, dict],
    verify_signature: Callable[[dict, "str | None"], "bool | None"] = default_verify_signature,
) -> BatchProvenanceReport:
    """Gate a batch of provenance blocks; admits none silently."""
    return BatchProvenanceReport(
        [gate_provenance(b, registry, verify_signature) for b in blocks]
    )
