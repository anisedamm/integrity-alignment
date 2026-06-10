"""Tests for canonicalization + content hashing (the WHAT primitive)."""

from __future__ import annotations

import pytest

from integrity_pipeline.canonical import (
    canonicalize,
    content_digest,
    content_digest_multi,
    raw_digest,
    fingerprint,
    UnsupportedContentError,
)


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


# --- domain separation: different input classes must never collide ---------

def test_string_does_not_collide_with_its_bytes():
    assert content_digest("abc") != content_digest(b"abc")


def test_string_does_not_collide_with_structured_json():
    # "[1,2]" the text must not share a fingerprint with [1,2] the list.
    assert content_digest("[1,2]") != content_digest([1, 2])
    assert content_digest('{"a":1}') != content_digest({"a": 1})


# --- raw (exact) vs canonical (matching) ----------------------------------

def test_raw_digest_is_exact_not_normalized():
    # Canonical merges CRLF/LF; raw must keep them distinct (exact bytes).
    assert content_digest("a\r\nb") == content_digest("a\nb")
    assert raw_digest("a\r\nb") != raw_digest("a\nb")


def test_raw_and_canonical_are_distinct_domains():
    assert raw_digest("abc") != content_digest("abc")
    assert raw_digest("abc") != raw_digest(b"abc")  # str vs bytes, even raw


def test_raw_digest_rejects_structured_content():
    with pytest.raises(UnsupportedContentError):
        raw_digest([1, 2])


# --- determinism / portability hazards ------------------------------------

def test_nan_and_infinity_are_rejected_not_silently_hashed():
    with pytest.raises(UnsupportedContentError):
        content_digest(float("nan"))
    with pytest.raises(UnsupportedContentError):
        content_digest(float("inf"))


def test_unsupported_content_raises_typed_error():
    with pytest.raises(UnsupportedContentError):
        content_digest({1, 2})  # a set is not JSON-serializable


# --- bound multi-hash ------------------------------------------------------

def test_fingerprint_commits_to_all_algorithms():
    fp = fingerprint("framework v1")
    assert fp.startswith("multi-sha256:")
    assert fp == fingerprint("framework v1")           # deterministic
    assert fp != fingerprint("framework v2")           # content-sensitive
