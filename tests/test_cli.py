"""CLI robustness: clean errors on bad input, and binary imprint support."""

from __future__ import annotations

from authorship import Imprinter, Ledger
from authorship.__main__ import main

PNG = b"\x89PNG\r\n\x1a\n\x00\x01\x02\x03"


def _seed(tmp_path):
    led = tmp_path / "l.jsonl"
    Imprinter(Ledger(led)).imprint(text="hello world", author="x", title="H",
                                   artifact_id="h", source="author")
    return led


def test_trace_missing_record_is_a_clean_error(tmp_path, capsys):
    led = _seed(tmp_path)
    rc = main(["--ledger", str(led), "trace", "nope"])
    err = capsys.readouterr().err
    assert rc == 1 and err.startswith("error:") and "nope" in err


def test_accrue_missing_record_is_a_clean_error(tmp_path, capsys):
    led = _seed(tmp_path)
    rc = main(["--ledger", str(led), "accrue", "nope", "--log", str(tmp_path / "a.jsonl")])
    assert rc == 1 and capsys.readouterr().err.startswith("error:")


def test_cert_missing_record_is_a_clean_error(tmp_path, capsys):
    led = _seed(tmp_path)
    rc = main(["--ledger", str(led), "cert", "nope"])
    assert rc == 1 and capsys.readouterr().err.startswith("error:")


def test_verify_cert_malformed_json_is_a_clean_error(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{ not json")
    rc = main(["verify-cert", str(bad)])
    assert rc == 1 and capsys.readouterr().err.startswith("error:")


def test_missing_file_is_a_clean_error(tmp_path, capsys):
    rc = main(["--ledger", str(tmp_path / "l.jsonl"), "gauge", str(tmp_path / "nope.txt")])
    assert rc == 1 and capsys.readouterr().err.startswith("error:")


def test_imprint_handles_a_binary_file(tmp_path, capsys):
    led = tmp_path / "l.jsonl"
    photo = tmp_path / "photo.png"
    photo.write_bytes(PNG)
    rc = main(["--ledger", str(led), "imprint", str(photo), "--author", "x", "--id", "p"])
    out = capsys.readouterr().out
    assert rc == 0 and "image" in out               # detected + recorded as image
    rec = Ledger(led).records[0]
    assert rec.info_type == "image" and rec.content_hash       # hashed for integrity
