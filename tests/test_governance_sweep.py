"""Tests for the composed out-of-band governance sweep."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import yaml

from integrity_pipeline import (
    ProvenanceStore,
    Quarantine,
    gate_provenance,
    derive_provenance,
    load_source_registry,
    governance_sweep,
    RightsEvent,
    Verdict,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE_REGISTRY = ROOT / "trusted_source_registry.yaml"
PROXY_REGISTRY = ROOT / "proxy_registry.yaml"
RIGHTS_REGISTRY = ROOT / "rights_registry.yaml"
REGISTRY = load_source_registry(SOURCE_REGISTRY)


def prov(record_id: str, **overrides) -> dict:
    block = {
        "record_id": record_id, "source_id": "ingest-a", "acquisition_method": "internal",
        "access_class": "public", "license": "proprietary", "authorization_ref": "n/a",
        "consent_ref": "n/a", "acquired_at": "2026-06-01T00:00:00Z",
        "integrity_digest": "sha256:abc", "provenance_signature": "sig:ok",
    }
    block.update(overrides)
    return block


def admitted_store(n: int) -> ProvenanceStore:
    store = ProvenanceStore()
    for i in range(n):
        b = prov(f"rec-{i}")
        store.add(b, gate_provenance(b, REGISTRY))
    return store


def _registry_file(tmp_path: Path, name: str, ingest_status: str) -> Path:
    data = {
        "sources": [
            {
                "id": "ingest-a", "access_class": "public",
                "permitted_methods": ["internal", "licensed_api"],
                "permitted_licenses": ["proprietary", "CC-BY-4.0", "CC-BY-SA-4.0"],
                "requires_consent": False, "authenticity_scheme": "none",
                "jurisdictions": ["US", "EU"], "status": ingest_status,
                "set_by": "t", "set_on": "2026-05-01", "review_due": "2026-11-01",
            },
            {
                "id": "internal-derived", "access_class": "public",
                "permitted_methods": ["internal"],
                "permitted_licenses": ["proprietary", "CC-BY-4.0", "CC-BY-SA-4.0"],
                "requires_consent": False, "authenticity_scheme": "hmac-sha256",
                "key": "derived-secret", "status": "active",
                "set_by": "t", "set_on": "2026-05-01", "review_due": "2026-11-01",
            },
        ]
    }
    p = tmp_path / name
    p.write_text(yaml.safe_dump(data))
    return p


def test_clean_sweep_composes_all_parts():
    store = admitted_store(25)  # >= audit min_history so the source is judged
    q = Quarantine()
    bad = prov("bad", license="GPL-3.0")
    q.add(bad, gate_provenance(bad, REGISTRY))  # BLOCKED -> awaiting adjudication
    events = [RightsEvent("takedown", "2026-07-01", record_id=f"rec-{i}") for i in range(4)]

    report = governance_sweep(
        store, source_registry_path=SOURCE_REGISTRY, proxy_registry_path=PROXY_REGISTRY,
        rights_registry_path=RIGHTS_REGISTRY, events=events, quarantine=q,
    )
    assert report.resweep.changes == []        # registries unchanged -> no flips
    assert report.overdue_reviews == []        # nothing overdue today
    assert report.quarantine_pending == 1
    assert report.rights is not None and report.rights.alarms  # takedowns surfaced
    assert "awaiting adjudication" in report.headline


def test_sweep_flags_overdue_reviews_across_registries():
    report = governance_sweep(
        admitted_store(1), source_registry_path=SOURCE_REGISTRY,
        proxy_registry_path=PROXY_REGISTRY, rights_registry_path=RIGHTS_REGISTRY,
        as_of=date(2027, 1, 1),
    )
    kinds = {o.kind for o in report.overdue_reviews}
    assert {"proxy", "source", "grant"} <= kinds  # all three registries enforced


def test_sweep_propagates_revocation_and_taint_end_to_end(tmp_path):
    active = load_source_registry(_registry_file(tmp_path, "active.yaml", "active"))
    store = ProvenanceStore()
    p = prov("p")
    store.add(p, gate_provenance(p, active))
    child = derive_provenance(
        [p], registry=active, record_id="child", source_id="internal-derived",
        integrity_digest="sha256:c", attribution=["p"],
    )
    store.add(child, gate_provenance(child, active))
    assert store.get("child").verdict is Verdict.PASS

    revoked_path = _registry_file(tmp_path, "revoked.yaml", "revoked")
    report = governance_sweep(
        store, source_registry_path=revoked_path, proxy_registry_path=PROXY_REGISTRY,
        rights_registry_path=RIGHTS_REGISTRY,
    )
    assert store.get("p").verdict is Verdict.BLOCKED      # source revoked
    assert store.get("child").verdict is Verdict.BLOCKED  # tainted via lineage
    assert len(report.resweep.revoked) >= 2
