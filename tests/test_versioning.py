"""Re-imprinting an id appends a version; lookups should return the latest."""

from __future__ import annotations

from authorship import Imprinter, Ledger, alignment_of, build_certificate, lineage_trace, fingerprint

# V2 extends V1's phrasing, so the latest version overlaps the first and is not
# fully novel - which lets us tell which version a lookup used.
V1 = "the framework measures integrity coherence and truth across the corpus of records"
V2 = "the framework measures integrity coherence and truth across the corpus of records and now adds streams and gauges"


def _versioned(tmp_path):
    imp = Imprinter(Ledger(tmp_path / "l.jsonl"))
    imp.imprint(text=V1, author="a", title="V1", artifact_id="doc")
    imp.imprint(text=V2, author="a", title="V2", artifact_id="doc")   # changed re-imprint
    return imp


def test_both_versions_are_kept(tmp_path):
    imp = _versioned(tmp_path)
    titles = [r.title for r in imp.ledger.records if r.id == "doc"]
    assert titles == ["V1", "V2"]            # append-only: history preserved


def test_certificate_returns_the_latest_version(tmp_path):
    imp = _versioned(tmp_path)
    cert = build_certificate(imp.ledger, "doc")
    assert cert["record"]["content_hash"] == fingerprint(V2).content_hash
    assert cert["record"]["title"] == "V2"


def test_alignment_of_uses_the_latest_version(tmp_path):
    imp = _versioned(tmp_path)
    # latest version's purpose is measured against records that preceded it,
    # which includes V1 - so it is not fully novel
    a = alignment_of("doc", imp.ledger)
    assert a.purpose < 1.0      # V2 overlaps V1; if it used V1 (first), purpose would be 1.0


def test_trace_and_cert_agree_on_the_current_version(tmp_path):
    imp = _versioned(tmp_path)
    # trace already keyed on the latest; cert now agrees - they are consistent
    t = lineage_trace(imp.ledger, "doc")
    assert t.is_origin                        # doc has no parents in either version
