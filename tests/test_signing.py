"""Tests for Ed25519 signing: the primitive, the wrapper, and signed records."""

from __future__ import annotations

import os

from authorship import Ledger, Signer, verify_signature
from authorship import _ed25519 as ed

TEXT = "A status check is a proxy for correctness, not a verdict on truth."


# --- The primitive (RFC 8032) ---------------------------------------------

def test_rfc8032_test1_public_vector_verifies():
    # RFC 8032 Section 7.1, TEST 1: public key, empty message, signature.
    pk = bytes.fromhex(
        "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
    )
    sig = bytes.fromhex(
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e0652249015"
        "55fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
    )
    assert ed.verify(pk, b"", sig)


def test_roundtrip_and_security_properties():
    sk = os.urandom(32)
    pk = ed.secret_to_public(sk)
    msg = b"this was mine first"
    sig = ed.sign(sk, msg)
    assert ed.verify(pk, msg, sig)
    assert not ed.verify(pk, msg + b"!", sig)          # tampered message
    flipped = bytearray(sig); flipped[0] ^= 1
    assert not ed.verify(pk, msg, bytes(flipped))      # tampered signature
    assert not ed.verify(ed.secret_to_public(os.urandom(32)), msg, sig)  # wrong key


def test_public_key_derivation_is_deterministic():
    sk = os.urandom(32)
    assert ed.secret_to_public(sk) == ed.secret_to_public(sk)


# --- The Signer wrapper ---------------------------------------------------

def test_signer_generate_and_sign_verify():
    s = Signer.generate()
    assert len(s.public_key_hex) == 64
    sig = s.sign("hello")
    assert verify_signature(s.public_key_hex, sig, "hello")
    assert not verify_signature(s.public_key_hex, sig, "tampered")


def test_signer_save_load_roundtrip(tmp_path):
    s = Signer.generate()
    path = s.save(tmp_path / ".authorship_key")
    loaded = Signer.load(path)
    assert loaded.public_key_hex == s.public_key_hex


def test_verify_signature_is_false_on_garbage():
    assert not verify_signature("", "", "x")
    assert not verify_signature("zz", "zz", "x")


# --- Signed ledger records ------------------------------------------------

def _ledger(tmp_path):
    return Ledger(tmp_path / "ledger.jsonl")


def test_register_with_signer_signs_the_entry(tmp_path):
    led = _ledger(tmp_path)
    s = Signer.generate()
    rec = led.register(artifact_id="a", author="anise.damm", title="A", text=TEXT, signer=s)
    assert rec.author_signature and rec.public_key == s.public_key_hex
    assert verify_signature(rec.public_key, rec.author_signature, rec.entry_hash)


def test_verify_reports_and_validates_signatures(tmp_path):
    led = _ledger(tmp_path)
    s = Signer.generate()
    led.register(artifact_id="a", author="x", title="A", text=TEXT, signer=s)
    led.register(artifact_id="b", author="x", title="B", text=TEXT + " more", signer=s)
    v = led.verify()
    assert v.ok and v.signed == 2 and v.signatures_ok


def test_verify_pinned_to_public_key(tmp_path):
    led = _ledger(tmp_path)
    s = Signer.generate()
    led.register(artifact_id="a", author="x", title="A", text=TEXT, signer=s)
    assert led.verify(expected_public_key=s.public_key_hex).ok
    other = Signer.generate()
    v = led.verify(expected_public_key=other.public_key_hex)
    assert not v.ok and "unexpected key" in v.reason


def test_tampering_a_signed_record_breaks_it(tmp_path):
    led = _ledger(tmp_path)
    s = Signer.generate()
    led.register(artifact_id="a", author="x", title="A", text=TEXT, signer=s)
    led.records[0].author = "impostor"          # alter content after signing
    assert not led.verify().ok                   # chain hash no longer matches


def test_forging_a_signature_is_caught(tmp_path):
    led = _ledger(tmp_path)
    s = Signer.generate()
    rec = led.register(artifact_id="a", author="x", title="A", text=TEXT, signer=s)
    rec.author_signature = rec.author_signature[:-2] + ("00" if rec.author_signature[-2:] != "00" else "11")
    v = led.verify()
    assert not v.ok and not v.signatures_ok


def test_unsigned_records_still_verify(tmp_path):
    led = _ledger(tmp_path)
    led.register(artifact_id="a", author="x", title="A", text=TEXT)
    v = led.verify()
    assert v.ok and v.signed == 0 and v.signatures_ok
