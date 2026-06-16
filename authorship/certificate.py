"""Certificates: a portable, independently-verifiable proof for one piece.

Most checks need the whole ledger. A certificate is the evidence for a *single*
artifact, exported on its own: the record - its content hashes, author, timestamp,
license, anchor, and (if present) the signature and public key. A third party with
only the certificate (and, optionally, the content) can verify, without the ledger:

  * **internal integrity** - the recorded `entry_hash` still matches the record's
    contents, so the certificate has not been altered;
  * **identity** - if signed, the signature verifies under the stated public key
    (pin it to a key you trust to defeat a forger re-signing under their own);
  * **the content** - if you supply the bytes, they hash to the certificate's hash.

An unsigned certificate proves integrity only; identity is proven by the
signature, exactly as in the ledger. Pure standard library.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .fingerprint import fingerprint, fingerprint_bytes
from .ledger import AuthorshipRecord, Ledger
from .signing import verify_signature

CERT_FORMAT = "authorship-certificate/1"


@dataclass
class CertVerification:
    ok: bool
    signed: bool = False
    signature_valid: bool | None = None
    content_matches: bool | None = None
    detail: str = ""

    @property
    def summary(self) -> str:
        return f"{'VALID' if self.ok else 'INVALID'}: {self.detail}"


def build_certificate(ledger: Ledger, record_id: str) -> dict:
    """Export a single record as a self-contained certificate."""
    # The latest record for an id is its current version (re-imprints append).
    rec = next((r for r in reversed(ledger.records) if r.id == record_id), None)
    if rec is None:
        raise KeyError(f"no record '{record_id}' in the ledger")
    return {"format": CERT_FORMAT, "record": asdict(rec)}


def verify_certificate(
    cert: dict,
    *,
    content: str | bytes | None = None,
    expected_public_key: str | None = None,
) -> CertVerification:
    """Verify a certificate on its own (optionally against the content + a key)."""
    try:
        rec = AuthorshipRecord(**cert["record"])
    except (KeyError, TypeError) as exc:
        return CertVerification(ok=False, detail=f"malformed certificate: {exc}")

    if rec.compute_hash() != rec.entry_hash:
        return CertVerification(
            ok=False, signed=bool(rec.author_signature),
            detail="entry_hash does not match the record contents (altered)",
        )

    signed = bool(rec.author_signature)
    sig_valid: bool | None = None
    if signed:
        if expected_public_key and rec.public_key != expected_public_key:
            return CertVerification(
                ok=False, signed=True, signature_valid=False,
                detail="signed by an unexpected key",
            )
        sig_valid = verify_signature(rec.public_key, rec.author_signature, rec.entry_hash)
        if not sig_valid:
            return CertVerification(
                ok=False, signed=True, signature_valid=False,
                detail="signature does not verify",
            )

    content_matches: bool | None = None
    if content is not None:
        fp = fingerprint_bytes(content) if isinstance(content, bytes) else fingerprint(content)
        content_matches = fp.content_hash == rec.content_hash
        if not content_matches:
            return CertVerification(
                ok=False, signed=signed, signature_valid=sig_valid,
                content_matches=False,
                detail="content does not match the certificate hash",
            )

    detail = "certificate verifies"
    if not signed:
        detail += " (unsigned: integrity only, identity not proven)"
    return CertVerification(
        ok=True, signed=signed, signature_valid=sig_valid,
        content_matches=content_matches, detail=detail,
    )
