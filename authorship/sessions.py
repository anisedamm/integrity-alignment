"""Session anchors: the cloud stream's account-attestation, as a checkable witness.

A record made in a web/remote session has no local key - but it does run through an
**authenticated channel**: an account, a verified email, a session. `session:`
records that channel as a record's anchor, the cloud-stream counterpart to a `git:`
commit. It is the anchor form of the dual stream the rest of `identity.py` builds:
where `git:` witnesses *when*, `session:` witnesses *through whom*.

Honesty, the same discipline as every other anchor (and as the OTS hook in
`otstamp.py`):

  * A session attestation is a **claim about a channel**, not a clock or key you
    control. Unsigned, it is reported **unverified** - trust extends only as far as
    the platform that issued it. Never faked, never a false green.
  * **Signed** by an issuer whose key you pin, it verifies to that issuer - proof as
    far as you trust them, exactly the bound a delegated key carries. It is never
    promoted to the custody proof a root signature gives; "verified" here means "the
    named issuer attested this session", not "the person typed every word".

Open and drop-in: it names whatever account/issuer is passed, wired to no one. Pure
standard library.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

SESSION_FILE = "authorship_session.json"   # default, published; holds no secret


@dataclass
class SessionAttestation:
    """A record of the authenticated channel a piece of work was produced through."""

    account: str                     # e.g. "github:anisedamm"
    session_ref: str                 # an opaque session id / URL
    issued_at: str                   # UTC ISO-8601
    email: str | None = None
    issuer: str | None = None        # the platform/agent attesting the session
    identity: str | None = None      # the unified identifier this session belongs to
    key_fingerprint: str | None = None  # the unified web-session key it signs under
    expires_at: str | None = None    # UTC ISO-8601; after this the witness is stale
    nonce: str | None = None         # unique per attestation; binds it against replay
    public_key: str | None = None    # issuer's ed25519 public key (hex), if signed
    signature: str | None = None     # ed25519 over signed_payload(), if signed

    def signed_payload(self) -> str:
        """The canonical content an issuer signs - everything but the signature."""
        d = {
            "account": self.account,
            "email": self.email,
            "session_ref": self.session_ref,
            "issued_at": self.issued_at,
            "issuer": self.issuer,
            "identity": self.identity,
            "key_fingerprint": self.key_fingerprint,
            "expires_at": self.expires_at,
            "nonce": self.nonce,
        }
        return json.dumps(d, sort_keys=True, separators=(",", ":"))

    def write(self, path: str | Path = SESSION_FILE) -> Path:
        p = Path(path)
        p.write_text(json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8")
        return p

    @classmethod
    def read(cls, path: str | Path) -> "SessionAttestation":
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))


def attest(
    *,
    account: str,
    session_ref: str,
    email: str | None = None,
    issuer: str | None = None,
    identity: str | None = None,
    key_fingerprint: str | None = None,
    issued_at: str | None = None,
    ttl_seconds: int | None = None,
    nonce: str | None = None,
    signer=None,
) -> SessionAttestation:
    """Build a session attestation. Pass `signer` (the issuer's key) to sign it;
    unsigned, it is an honest recorded claim that verifies as *unverified*.

    `identity` and `key_fingerprint` link this session into a **constellation** -
    the set of web sessions that roll up to one unified identifier and its unified
    web-session (cloud) key. `ttl_seconds` sets an expiry so a stale attestation
    stops counting as a current witness; a per-attestation `nonce` binds it against
    replay (both are folded into the signed payload).
    """
    issued = issued_at or datetime.now(timezone.utc).isoformat()
    expires = None
    if ttl_seconds is not None:
        expires = (datetime.fromisoformat(issued) + timedelta(seconds=ttl_seconds)).isoformat()
    att = SessionAttestation(
        account=account,
        session_ref=session_ref,
        issued_at=issued,
        email=email,
        issuer=issuer,
        identity=identity,
        key_fingerprint=key_fingerprint,
        expires_at=expires,
        nonce=nonce or os.urandom(8).hex(),
    )
    if signer is not None:
        att.public_key = signer.public_key_hex
        att.signature = signer.sign(att.signed_payload())
    return att


SESSIONS_LOG = "authorship_sessions.jsonl"   # append-only record of the constellation


def append_session(att: SessionAttestation, path: str | Path = SESSIONS_LOG) -> Path:
    """Append a session attestation to the constellation log (one JSON per line)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(att), separators=(",", ":")) + "\n")
    return p


def load_sessions(path: str | Path = SESSIONS_LOG) -> list[SessionAttestation]:
    """Read every session attestation from the constellation log."""
    p = Path(path)
    if not p.exists():
        return []
    out: list[SessionAttestation] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(SessionAttestation(**json.loads(line)))
    return out


@dataclass
class SessionVerification:
    resolved: bool | None        # True verified, False broken, None unverified-here
    timestamp: str | None
    detail: str


def verify_attestation(
    att: SessionAttestation,
    *,
    expected_public_key: str | None = None,
    now: str | None = None,
) -> SessionVerification:
    """Verify a session attestation as far as it can honestly be verified.

    Unsigned -> unverified (a recorded claim). Signed -> verified to the issuer's
    key (pinnable), or broken if the signature does not hold. An **expired**
    attestation is reported unverified (a stale witness, not a tampering failure),
    so freshness can never be replayed into a current proof. Trust never exceeds
    the issuer; this is corroboration of a channel, not custody proof.
    """
    from .signing import verify_signature

    if att.expires_at:
        current = now or datetime.now(timezone.utc).isoformat()
        if datetime.fromisoformat(current) > datetime.fromisoformat(att.expires_at):
            return SessionVerification(
                None, att.issued_at,
                f"session attestation expired at {att.expires_at} - a stale witness, "
                f"no longer current",
            )
    if not att.signature:
        return SessionVerification(
            None, att.issued_at,
            "account-attestation recorded; not cryptographically witnessed - "
            "trust extends only as far as the issuing platform",
        )
    if expected_public_key and att.public_key != expected_public_key:
        return SessionVerification(
            False, att.issued_at, "session attestation signed by an unexpected key"
        )
    if verify_signature(att.public_key, att.signature, att.signed_payload()):
        who = att.issuer or "the issuer"
        return SessionVerification(
            True, att.issued_at,
            f"session attestation verified under {who}'s key - "
            f"proof as far as you trust {who}, never custody",
        )
    return SessionVerification(
        False, att.issued_at, "session attestation signature does not verify"
    )
