"""The accrual log fills itself: imprinting auto-snapshots affected pieces."""

from __future__ import annotations

from authorship import Imprinter, Ledger, history

TEXT = "a foundational idea about proxies, integrity, and aligned pieces of truth"


def _imp(tmp_path):
    log = tmp_path / "alignment_log.jsonl"
    return Imprinter(Ledger(tmp_path / "l.jsonl"), accrual_log=log), log


def test_imprint_auto_snapshots_the_new_piece(tmp_path):
    imp, log = _imp(tmp_path)
    imp.imprint(text=TEXT, author="x", title="A", artifact_id="a")
    pts = history("a", log)
    assert len(pts) == 1 and pts[0].value == 0.0     # baseline at birth recorded


def test_derivation_auto_snapshots_the_parent_climbing(tmp_path):
    imp, log = _imp(tmp_path)
    imp.imprint(text=TEXT, author="x", title="A", artifact_id="a")
    imp.derive(text=TEXT + " extended elsewhere", author="y", title="B",
               artifact_id="b", parents=["a"])
    parent = history("a", log)
    assert len(parent) == 2                            # birth + after the derivation
    assert parent[0].value == 0.0 and parent[1].value > 0.0
    assert parent[1].influence == 1


def test_independent_restatement_auto_snapshots_the_corroborated_piece(tmp_path):
    imp, log = _imp(tmp_path)
    imp.imprint(text=TEXT, author="x", title="A", artifact_id="a")
    imp.imprint(text=TEXT, author="y", title="A2", artifact_id="a2")   # different author, same content
    a_hist = history("a", log)
    assert a_hist[-1].value > 0.0                      # 'a' auto-snapshotted as corroborated
    assert "y" in a_hist[-1].corroborators


def test_no_log_means_no_auto_snapshot(tmp_path):
    imp = Imprinter(Ledger(tmp_path / "l.jsonl"))      # accrual_log not set
    imp.imprint(text=TEXT, author="x", title="A", artifact_id="a")
    assert not (tmp_path / "alignment_log.jsonl").exists()


def test_retraction_auto_snapshots_the_collapsed_target(tmp_path):
    imp, log = _imp(tmp_path)
    imp.imprint(text=TEXT, author="x", title="A", artifact_id="a")
    imp.imprint(text=TEXT, author="y", title="A2", artifact_id="a2")    # corroborates a
    assert history("a", log)[-1].value > 0.0
    imp.retract(target_id="a", author="x", reason="withdrawn")
    assert history("a", log)[-1].value == 0.0          # collapse is recorded too
