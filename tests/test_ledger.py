"""Tests for the append-only attestation ledger (the UNCHANGED pillar)."""

from __future__ import annotations

import dataclasses

from integrity_pipeline import AttestationLedger
from integrity_pipeline.ledger import GENESIS
from integrity_pipeline.canonical import raw_digest


def make_ledger() -> AttestationLedger:
    led = AttestationLedger()
    led.attest("theory of X", record_id="thy-1", originator="anise.damm", created_on="2026-06-01")
    led.attest("framework Y", record_id="fmk-1", originator="anise.damm", created_on="2026-06-02")
    return led


def test_append_builds_a_linked_chain():
    led = make_ledger()
    assert len(led) == 2
    e0, e1 = led.all()
    assert e0.prev_hash == GENESIS
    assert e1.prev_hash == e0.entry_hash      # chained
    assert led.head == e1.entry_hash
    assert e0.raw_digest == raw_digest("theory of X")  # exact-content binding


def test_intact_chain_verifies_clean():
    assert make_ledger().verify() == []


def test_editing_a_field_is_detected():
    # Tamper a recorded digest without recomputing the hash -> mismatch.
    led = make_ledger()
    led._entries[0] = dataclasses.replace(led._entries[0], raw_digest="sha256:forged")
    problems = led.verify()
    assert any("tampered" in p for p in problems)


def test_breaking_a_link_is_detected():
    led = make_ledger()
    led._entries[1] = dataclasses.replace(led._entries[1], prev_hash="genesis:0")
    problems = led.verify()
    assert any("broken chain link" in p for p in problems)


def test_reordering_is_detected():
    led = make_ledger()
    led._entries.reverse()  # seqs no longer match positions, links break
    assert led.verify() != []


def test_for_record_returns_a_records_attestations():
    led = make_ledger()
    led.attest("theory of X v2", record_id="thy-1", originator="anise.damm", created_on="2026-07-01")
    assert [a.created_on for a in led.for_record("thy-1")] == ["2026-06-01", "2026-07-01"]


def test_save_and_load_roundtrip_stays_verifiable(tmp_path):
    led = make_ledger()
    path = tmp_path / "ledger.json"
    led.save(path)
    reloaded = AttestationLedger.load(path)
    assert len(reloaded) == 2
    assert reloaded.verify() == []
    assert reloaded.head == led.head


# --- the two-role mirror: originator (source) vs constructor (builder) -----

def test_concept_is_self_originated():
    led = AttestationLedger()
    c = led.attest_concept("an original theory", record_id="thy", originator="anise.damm", created_on="2026-06-01")
    assert c.kind == "concept"
    assert c.originator == "anise.damm" and c.constructor == "anise.damm"
    assert c.derived_from == []


def test_construction_records_builder_but_source_flows_through():
    led = AttestationLedger()
    led.attest_concept("an original theory", record_id="thy", originator="anise.damm", created_on="2026-06-01")
    code = led.attest_construction(
        "def theory(): ...", record_id="thy-impl", originator="anise.damm",
        constructor="claude", derived_from=["thy"], created_on="2026-06-02",
    )
    assert code.kind == "construction"
    assert code.constructor == "claude"        # the building agent, recorded as provenance
    assert code.originator == "anise.damm"     # the source flows through
    assert code.derived_from == ["thy"]


def test_construction_mirrors_back_to_its_human_source():
    led = AttestationLedger()
    led.attest_concept("an original theory", record_id="thy", originator="anise.damm", created_on="2026-06-01")
    led.attest_construction(
        "code", record_id="impl", originator="anise.damm", constructor="claude",
        derived_from=["thy"], created_on="2026-06-02",
    )
    roots = led.concept_roots("impl")
    assert [r.record_id for r in roots] == ["thy"]
    assert led.attributed_source("impl") == "anise.damm"  # the IP source, traced


def test_source_traces_through_a_chain_of_constructions():
    # concept -> construction -> further construction; the source still resolves.
    led = AttestationLedger()
    led.attest_concept("seed idea", record_id="seed", originator="anise.damm", created_on="2026-06-01")
    led.attest_construction(
        "v1", record_id="v1", originator="anise.damm", constructor="claude",
        derived_from=["seed"], created_on="2026-06-02",
    )
    led.attest_construction(
        "v2 built on v1", record_id="v2", originator="anise.damm", constructor="claude",
        derived_from=["v1"], created_on="2026-06-03",
    )
    assert led.attributed_source("v2") == "anise.damm"
    assert led.verify() == []  # the whole mirror is tamper-evident
