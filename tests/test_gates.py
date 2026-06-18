"""Tests for the integrity question gates.

Each gate poses one load-bearing integrity question, answers PASS / FAIL / N/A,
and carries what a pass proves plus the gap it leaves. Blocking (soundness) gates
fail the build; advisory (standing) gates surface an honest 'no' without blocking.
"""

from __future__ import annotations

import json
from dataclasses import asdict

from authorship import Imprinter, Ledger, Signer, run_gates, write_manifest
from authorship.__main__ import main

TEXT = "an original, clearly attributed framework idea about integrity and aligned threads"


def _imp(tmp_path):
    return Imprinter(Ledger(tmp_path / "l.jsonl"))


def _gate(report, gate_id):
    return next(g for g in report.results if g.id == gate_id)


def test_clean_ledger_passes_every_blocking_gate(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="anise.damm", title="W", artifact_id="w", source="author")
    man = tmp_path / "MANIFEST.md"
    write_manifest(imp.ledger, man)
    report = run_gates(imp.ledger, manifest_path=man, run_self_check=False)
    assert report.ok
    assert all(g.passed is True for g in report.blocking)
    # the discerned blocking set is present and green
    for gid in ("chain-intact", "signatures-valid", "anchors-resolve",
                "provenance-named", "manifest-fresh"):
        assert _gate(report, gid).passed is True


def test_every_gate_tells_the_truth_about_the_gap(tmp_path):
    """The spine: a check is a proxy, not a proof - so each gate states proof and gap."""
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="a", title="W", artifact_id="w")
    report = run_gates(imp.ledger, run_self_check=False)
    for g in report.results:
        assert g.proves.strip(), f"{g.id} must say what it proves"
        assert g.gap.strip(), f"{g.id} must name the gap it leaves"
        assert g.status in ("PASS", "FAIL", "N/A")


def test_tampering_fails_the_chain_gate(tmp_path):
    led = tmp_path / "l.jsonl"
    imp = Imprinter(Ledger(led))
    imp.imprint(text=TEXT, author="a", title="W", artifact_id="w", source="author")
    imp.ledger.records[0].author = "forger"      # alter recorded content
    led.write_text(json.dumps(asdict(imp.ledger.records[0]), separators=(",", ":")) + "\n")
    report = run_gates(Ledger(led), run_self_check=False)
    assert not report.ok
    assert _gate(report, "chain-intact").passed is False


def test_pinned_identity_fails_the_signature_gate_on_a_foreign_key(tmp_path):
    imp = _imp(tmp_path)
    me = Signer.generate()
    imp.imprint(text=TEXT, author="a", title="W", artifact_id="w", signer=me)
    # pinned to my own key: signatures verify
    assert run_gates(imp.ledger, expected_public_key=me.public_key_hex,
                     run_self_check=False).ok
    # pinned to a stranger's key: the signature gate fails
    other = Signer.generate()
    report = run_gates(imp.ledger, expected_public_key=other.public_key_hex,
                       run_self_check=False)
    assert not report.ok
    assert _gate(report, "signatures-valid").passed is False


def test_manifest_freshness_gate(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="a", title="W", artifact_id="w")
    man = tmp_path / "MANIFEST.md"
    write_manifest(imp.ledger, man)
    assert _gate(run_gates(imp.ledger, manifest_path=man, run_self_check=False),
                 "manifest-fresh").passed is True

    imp.imprint(text=TEXT + " more", author="a", title="W2", artifact_id="w2")  # ledger grows
    stale = run_gates(imp.ledger, manifest_path=man, run_self_check=False)
    assert _gate(stale, "manifest-fresh").passed is False
    assert not stale.ok


def test_absent_manifest_is_not_a_failure(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="a", title="W", artifact_id="w")
    report = run_gates(imp.ledger, manifest_path=None, run_self_check=False)
    assert _gate(report, "manifest-fresh").passed is None   # N/A
    assert report.ok                                          # and that is not a failure


def test_unattributed_work_fails_the_provenance_gate(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    led.register(artifact_id="w", author="", title="W", text=TEXT)   # no owner named
    report = run_gates(led, run_self_check=False)
    assert _gate(report, "provenance-named").passed is False
    assert not report.ok


def test_retraction_is_advisory_not_blocking(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="a", title="W", artifact_id="w")
    imp.retract(target_id="w", author="a", reason="superseded")
    report = run_gates(imp.ledger, run_self_check=False)
    assert _gate(report, "standing-clean").passed is False   # a retraction is on file
    assert report.ok                                          # legitimate, never blocks


def test_open_dispute_is_advisory_not_blocking(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="x", title="P", artifact_id="p")
    imp.imprint(text=TEXT + " variant", author="y", title="Q", artifact_id="q")
    imp.dispute(a_id="p", b_id="q", author="z", reason="they conflict")
    report = run_gates(imp.ledger, run_self_check=False)
    g = _gate(report, "no-open-disputes")
    assert g.passed is False and "p" in g.detail and "q" in g.detail
    assert report.ok


def test_reflection_without_lineage_is_advisory_not_blocking(tmp_path):
    imp = _imp(tmp_path)
    imp.imprint(text=TEXT, author="a", title="M", artifact_id="m",
                source="mirror", source_actor="claude")   # a mirror with no parents
    report = run_gates(imp.ledger, run_self_check=False)
    assert _gate(report, "lineage-grounded").passed is False
    assert report.ok


def test_cli_gates_runs_and_reports_each_question(tmp_path, capsys):
    led = tmp_path / "l.jsonl"
    imp = Imprinter(Ledger(led))
    imp.imprint(text=TEXT, author="x", title="A", artifact_id="a", source="author")
    man = tmp_path / "MANIFEST.md"
    write_manifest(imp.ledger, man)
    rc = main(["--ledger", str(led), "gates", "--manifest", str(man), "-v"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "integrity question gates" in out
    assert "proves:" in out and "gap:" in out          # the spine is printed in verbose
    assert "[chain-intact]" in out
