"""Tests for P3 - the out-of-band rights-alignment audit."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from integrity_pipeline import (
    ProvenanceStore,
    ProvenanceResult,
    Verdict,
    gate_provenance,
    load_source_registry,
    audit_rights,
    RightsEvent,
)

REGISTRY = load_source_registry(Path(__file__).resolve().parents[1] / "trusted_source_registry.yaml")


def make_block(record_id: str, **overrides) -> dict:
    block = {
        "record_id": record_id,
        "source_id": "ingest-a",
        "acquisition_method": "internal",
        "access_class": "public",
        "license": "proprietary",
        "authorization_ref": "n/a",
        "consent_ref": "n/a",
        "acquired_at": "2026-06-01T00:00:00Z",
        "integrity_digest": "sha256:abc",
        "provenance_signature": "sig:ok",
    }
    block.update(overrides)
    return block


def admitted_store(source_id: str, n: int) -> ProvenanceStore:
    store = ProvenanceStore()
    for i in range(n):
        b = make_block(f"{source_id}-{i}", source_id=source_id)
        store.add(b, gate_provenance(b, REGISTRY))
    return store


def test_no_alarm_when_no_rights_events():
    report = audit_rights(admitted_store("ingest-a", 10), [], min_history=5)
    assert report.alarms == []
    assert report.audited == ["ingest-a"]


def test_alarm_when_admitted_records_keep_generating_events():
    store = admitted_store("ingest-a", 10)
    events = [RightsEvent("takedown", "2026-07-01", record_id=f"ingest-a-{i}") for i in range(4)]
    report = audit_rights(store, events, max_event_rate=0.1, min_history=5)
    assert len(report.alarms) == 1
    assert report.alarms[0].subject == "ingest-a"
    assert report.alarms[0].event_rate == 0.4  # 4 of 10


def test_source_level_event_taints_the_whole_source():
    store = admitted_store("ingest-a", 10)
    events = [RightsEvent("revocation", "2026-07-01", source_id="ingest-a")]
    report = audit_rights(store, events, min_history=5)
    assert len(report.alarms) == 1
    assert report.alarms[0].event_rate == 1.0


def test_sparse_source_is_unaudited_not_passed():
    report = audit_rights(admitted_store("ingest-a", 3), [], min_history=5)
    assert report.audited == []
    assert report.unaudited == ["ingest-a"]


def test_only_admitted_records_are_in_scope():
    # A blocked record (bad license) must not count toward the proxy's evidence.
    store = admitted_store("ingest-a", 6)
    bad = make_block("ingest-a-bad", license="GPL-3.0")
    store.add(bad, gate_provenance(bad, REGISTRY))  # BLOCKED, not admitted
    events = [RightsEvent("takedown", "2026-07-01", record_id="ingest-a-bad")]
    report = audit_rights(store, events, max_event_rate=0.1, min_history=5)
    # The event was on a blocked record, so it is not evidence -> no alarm.
    assert report.alarms == []


def test_headline_marks_lower_bound():
    report = audit_rights(admitted_store("ingest-a", 10), [], min_history=5)
    assert "lower-bound" in report.headline


def test_re_gated_record_still_counts_as_evidence():
    # A record admitted then flipped to BLOCKED by a rights event is the
    # STRONGEST evidence - it must not drop out of the audit.
    store = admitted_store("ingest-a", 6)
    store._set_verdict("ingest-a-0", Verdict.BLOCKED)  # re-gated, but ever_admitted
    events = [RightsEvent("takedown", "2026-07-01", record_id="ingest-a-0")]
    report = audit_rights(store, events, max_event_rate=0.1, min_history=5)
    assert len(report.alarms) == 1
    assert report.alarms[0].events == 1


def test_unattributable_events_are_surfaced_not_dropped():
    store = admitted_store("ingest-a", 6)
    events = [RightsEvent("complaint", "2026-07-01")]  # names no record or source
    report = audit_rights(store, events, min_history=5)
    assert report.unattributable_events == 1
    assert "unattributable" in report.headline


def test_trailing_window_excludes_stale_events():
    store = admitted_store("ingest-a", 10)
    events = [RightsEvent("takedown", "2025-01-01", record_id=f"ingest-a-{i}") for i in range(4)]
    # Lifetime (no window): the old events still alarm.
    assert audit_rights(store, events, max_event_rate=0.1, min_history=5).alarms
    # 90-day trailing window ending 2026-06-05: the 2025 events fall out.
    report = audit_rights(
        store, events, max_event_rate=0.1, min_history=5, window_days=90, as_of=date(2026, 6, 5)
    )
    assert report.alarms == []


def test_no_crash_when_a_block_lacks_source_id():
    store = admitted_store("ingest-a", 5)
    weird = make_block("weird")
    del weird["source_id"]
    store.add(weird, ProvenanceResult("weird", Verdict.PASS, []))  # legacy/malformed
    report = audit_rights(store, [], min_history=3)  # must not raise on a None source
    assert "<unknown>" in report.unaudited


def test_lineage_backtracing_implicates_derivatives():
    # ingest-b records are all derived from one ingest-a ancestor. A takedown on
    # the ancestor must implicate ingest-b's derivatives in ITS source audit.
    store = ProvenanceStore()
    anc = make_block("anc")  # ingest-a
    store.add(anc, gate_provenance(anc, REGISTRY))
    for i in range(6):
        d = make_block(f"deriv-{i}", source_id="ingest-b", derived_from=["anc"])
        store.add(d, gate_provenance(d, REGISTRY))
    events = [RightsEvent("takedown", "2026-07-01", record_id="anc")]
    report = audit_rights(store, events, max_event_rate=0.1, min_history=5)
    subjects = {a.subject for a in report.alarms}
    assert "ingest-b" in subjects  # derivatives implicated via lineage


def test_event_kind_is_weighted():
    store = admitted_store("ingest-a", 10)
    # 2 of 10 events. As takedowns (weight 1.0) the rate is 0.2; as complaints
    # (weight 0.3) it is 0.06 - below a 0.1 tolerance.
    takedowns = [RightsEvent("takedown", "2026-07-01", record_id=f"ingest-a-{i}") for i in range(2)]
    complaints = [RightsEvent("complaint", "2026-07-01", record_id=f"ingest-a-{i}") for i in range(2)]
    assert audit_rights(store, takedowns, max_event_rate=0.1, min_history=5).alarms
    assert audit_rights(store, complaints, max_event_rate=0.1, min_history=5).alarms == []
