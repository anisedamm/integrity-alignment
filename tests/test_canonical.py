"""Tests for canonicalization + content hashing (the WHAT primitive)."""

from __future__ import annotations

from integrity_pipeline.canonical import canonicalize, content_digest, content_digest_multi


def test_digest_format():
    d = content_digest("hello")
    assert d.startswith("sha256:") and len(d.split(":")[1]) == 64


def test_identical_content_hashes_identically():
    assert content_digest("a theory of everything") == content_digest("a theory of everything")


def test_line_endings_are_normalized():
    # CRLF vs LF must not change the fingerprint of the same logical text.
    assert content_digest("line1\r\nline2") == content_digest("line1\nline2")


def test_unicode_normalization_nfc():
    # "café" composed (U+00E9) vs decomposed (e + U+0301) -> same fingerprint.
    composed = "café"
    decomposed = "café"
    assert composed != decomposed
    assert content_digest(composed) == content_digest(decomposed)


def test_structured_content_is_key_order_independent():
    assert content_digest({"a": 1, "b": 2}) == content_digest({"b": 2, "a": 1})


def test_different_content_differs():
    assert content_digest("mine") != content_digest("mine.")


def test_bytes_pass_through_exactly():
    assert content_digest(b"\x00\x01\x02") == content_digest(b"\x00\x01\x02")


def test_multi_hash_has_independent_algorithms():
    digests = content_digest_multi("framework v1")
    assert set(digests) == {"sha256", "sha3_256"}
    assert digests["sha256"] != digests["sha3_256"]
    assert digests["sha256"].startswith("sha256:")


def test_canonicalize_returns_bytes():
    assert isinstance(canonicalize("x"), bytes)
