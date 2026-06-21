"""Identity: bind a person to their keys across two streams - computer and cloud.

The chain proves a record exists; a signature (`signing.py`) proves a record is
*yours* - but only where the private key lives. That leaves a gap the rest of the
system keeps running into: work built in a **web/remote session** has no local
key, so it cannot be signed as you, and it shows up unverified. The design
reasoning is in `docs/identity-flow.md`; this module is its first concrete slice.

The move is the one that document names: do not carry the root key into the cloud.
Give the cloud its **own** key, and record both as two streams of one identity:

  * **computer stream** - the key you hold locally (e.g. your SSH key). Custody:
    a signature under it is *proof*.
  * **cloud stream** - a **delegated** key that lives in the web environment,
    scoped and revocable. A signature under it is proof *as far as the delegation
    holds* - never the root key, never the same authority.

A person carries two identifiers, like a student's name and number: the
human-readable `author` name humans use, and a minted **system id** the framework
uses. This module records the binding `id -> names / emails / accounts / keys`
into a published file (`.authorship_identity.json`) and **attests it in the
ledger** (a `kind="identity"` record holds the file's fingerprint, so the binding
is tamper-evident the same way an imprinted document is).

Two disciplines carried wholesale from the rest of the repo:

  * **Proof vs. proxy.** A root-key signature is custody *proof*; a delegated-key
    signature is proof only as far as the delegation holds; recognising your
    *style* (a later step) is a *proxy*, never proof. `classify_key` keeps these
    in different words so the weaker can never wear the stronger's clothes.
  * **Place the work, never judge the person.** This binds keys a person *opts
    into*; it is descriptive, never a gate. It does not model, rank, or steer a
    person - the boundary Step 39 drew and refused to cross.

Pure standard library.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .fingerprint import fingerprint, jaccard
from .ledger import IDENTITY_KIND, NON_WORK_KINDS, Ledger
from .recognise import RECOGNITION_THRESHOLD

IDENTITY_FILE = "authorship_identity.json"

# Which stream a key belongs to. The computer stream is custody you hold; the
# cloud stream is a delegated key that lives in a remote environment.
STREAM_COMPUTER = "computer"
STREAM_CLOUD = "cloud"

# A key's role within an identity. A root key *is* the identity; a delegated key
# borrows a scoped, revocable slice of its authority.
ROLE_ROOT = "root"
ROLE_DELEGATED = "delegated"


@dataclass
class Key:
    """One signing key bound to an identity, on one of the two streams."""

    fingerprint: str
    fmt: str                      # "ssh" | "gpg" - how a verifier checks it
    role: str = ROLE_ROOT         # root (custody) | delegated (cloud)
    stream: str = STREAM_COMPUTER  # computer | cloud
    note: str = ""
    # A delegated key is only *authorised* once the root has ratified it. Until
    # then it is on file but proposed, not granted - so the cloud cannot quietly
    # vote itself authority the root never gave (the doc's anti-forgery rule).
    ratified: bool = False


@dataclass
class Identity:
    """A person's minted system id and the bindings that resolve to it."""

    id: str                       # the minted system id, e.g. "identity:anise"
    names: list[str] = field(default_factory=list)     # the human identifiers
    emails: list[str] = field(default_factory=list)
    accounts: list[str] = field(default_factory=list)  # e.g. "github:anisedamm"
    keys: list[Key] = field(default_factory=list)

    def canonical(self) -> str:
        """Stable JSON of the binding - what the ledger fingerprints and attests."""
        return json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))

    def write(self, root: str | Path = ".") -> Path:
        path = Path(root) / IDENTITY_FILE
        path.write_text(json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8")
        return path

    @classmethod
    def read(cls, root: str | Path = ".") -> "Identity | None":
        path = Path(root) / IDENTITY_FILE
        if not path.exists():
            return None
        data = json.loads(path.read_text())
        data["keys"] = [Key(**k) for k in data.get("keys", [])]
        return cls(**data)

    def key_by_fingerprint(self, fingerprint: str) -> Key | None:
        for k in self.keys:
            if k.fingerprint == fingerprint:
                return k
        return None

    @property
    def computer_keys(self) -> list[Key]:
        return [k for k in self.keys if k.stream == STREAM_COMPUTER]

    @property
    def cloud_keys(self) -> list[Key]:
        return [k for k in self.keys if k.stream == STREAM_CLOUD]

    @property
    def summary(self) -> str:
        lines = [f"identity {self.id}"]
        if self.names:
            lines.append(f"  names:    {', '.join(self.names)}")
        if self.emails:
            lines.append(f"  emails:   {', '.join(self.emails)}")
        if self.accounts:
            lines.append(f"  accounts: {', '.join(self.accounts)}")
        for k in self.keys:
            tag = k.role if k.role == ROLE_ROOT else (
                "delegated/ratified" if k.ratified else "delegated/proposed"
            )
            lines.append(
                f"  key [{k.stream:8}] {tag:18} {k.fmt}:{k.fingerprint}"
                + (f"  ({k.note})" if k.note else "")
            )
        return "\n".join(lines)


def record_identity(
    ledger: Ledger,
    identity: Identity,
    *,
    author: str,
    signer=None,
    recorded_at: str | None = None,
    external_anchor: str | None = None,
) -> "object":
    """Attest an identity binding in the ledger (tamper-evident, timestamped).

    The ledger holds only the binding's *fingerprint*, exactly as it does for an
    imprinted file - the readable binding lives in `authorship_identity.json`. Pass
    `signer` (a `signing.Signer`, your **root** authorship key) to sign the
    attestation: a root-signed identity record is the person's own ratification of
    the binding, which is what lets a delegated key be trusted as authorised.
    """
    return ledger.register(
        artifact_id=identity.id,
        author=author,
        title=f"Identity of {author}",
        text=identity.canonical(),
        kind=IDENTITY_KIND,
        source="author",
        external_anchor=external_anchor,
        recorded_at=recorded_at,
        signer=signer,
    )


@dataclass
class IdentityVerification:
    ok: bool
    reason: str = ""
    root_ratified: bool = False    # the latest attestation is signed by a key

    @property
    def summary(self) -> str:
        if not self.ok:
            return f"identity NOT verified: {self.reason}"
        rat = "root-ratified" if self.root_ratified else "unratified (no root signature yet)"
        return f"identity binding matches the ledger attestation - {rat}"


def verify_identity(ledger: Ledger, root: str | Path = ".") -> IdentityVerification:
    """Check the on-disk binding still matches its latest ledger attestation.

    Tamper-evidence, not authority: it proves the published binding is the one the
    chain recorded, and reports whether the attestation was root-signed. It does
    not, on its own, prove the keys are the person's - that is what registering
    them with a verifier (GitHub, an external anchor) and root-signing establish.
    """
    identity = Identity.read(root)
    if identity is None:
        return IdentityVerification(False, f"no {IDENTITY_FILE} on disk")
    attestations = [r for r in ledger.records
                    if r.kind == IDENTITY_KIND and r.id == identity.id]
    if not attestations:
        return IdentityVerification(False, f"no ledger attestation for {identity.id}")
    latest = attestations[-1]
    expected = fingerprint(identity.canonical()).content_hash
    if expected != latest.content_hash:
        return IdentityVerification(
            False, f"binding for {identity.id} differs from its ledger attestation "
            f"(content hash mismatch) - the file or the record changed"
        )
    return IdentityVerification(True, root_ratified=bool(latest.author_signature))


# Verification tiers for the key that signed a commit, strongest first. The words
# are kept distinct on purpose: only the root key earns "custody"; a delegated key
# is trusted only as far as its delegation; an unknown key earns nothing.
TIER_KEY_VERIFIED = "KEY-VERIFIED"   # root key (computer stream) - custody proof
TIER_DELEGATED = "DELEGATED"         # root-ratified delegated (cloud) key
TIER_PROPOSED = "PROPOSED"           # delegated key on file but not yet ratified
TIER_UNATTESTED = "UNATTESTED"       # not bound to this identity
TIER_BROKEN = "BROKEN"               # a signature that does not verify / bad key state


def classify_key(identity: Identity, fingerprint: str) -> tuple[str, str]:
    """Place the key that signed something in an honest verification tier.

    Returns ``(tier, explanation)``. This *describes* how far the signature
    reaches; it never gates - a low tier withholds a claim, it does not bar work.
    """
    key = identity.key_by_fingerprint(fingerprint)
    if key is None:
        return (TIER_UNATTESTED, "not a key bound to this identity")
    if key.role == ROLE_ROOT:
        return (TIER_KEY_VERIFIED,
                "signed by a root key (computer stream) - custody proof when the "
                "signature verifies")
    if key.ratified:
        return (TIER_DELEGATED,
                "signed by a root-ratified delegated key (cloud stream) - proof as "
                "far as the delegation holds, never the root key itself")
    return (TIER_PROPOSED,
            "a delegated key on file but not yet root-ratified - account-attested "
            "at most, not custody")


def ratify(
    ledger: Ledger,
    identity: Identity,
    *,
    root_signer,
    author: str | None = None,
    root: str | Path = ".",
    delegates: list[str] | None = None,
    recorded_at: str | None = None,
) -> "object":
    """Root-ratify delegated keys - the act that flips PROPOSED -> DELEGATED.

    A delegated (cloud) key is trusted only once the **root** has authorised it.
    This marks the named delegated keys (or all of them) as ratified, rewrites the
    binding, and records a **root-signed** attestation of it - so the authority is
    the root's own signature, not a flag the cloud set for itself. Run it where the
    root key lives (your computer), never from a delegated environment.
    """
    targets = set(delegates) if delegates else {
        k.fingerprint for k in identity.keys if k.role == ROLE_DELEGATED
    }
    touched = [k for k in identity.keys
               if k.role == ROLE_DELEGATED and k.fingerprint in targets]
    if not touched:
        raise ValueError("no delegated keys to ratify in this identity")
    for k in touched:
        k.ratified = True
    identity.write(root)
    return record_identity(
        ledger,
        identity,
        author=author or (identity.names[0] if identity.names else identity.id),
        signer=root_signer,
        recorded_at=recorded_at,
    )


def effective_tier(
    identity: Identity, fingerprint: str, *, root_ratified: bool
) -> tuple[str, str]:
    """Like `classify_key`, but honest about the ledger: a delegated key counts as
    DELEGATED only when the binding's latest attestation is actually root-signed.

    A `ratified` flag with no root signature behind it is downgraded to PROPOSED,
    so the flag can never out-run the signature that is supposed to back it - the
    same anti-Goodhart move the whole repo runs on, applied to identity.
    """
    tier, why = classify_key(identity, fingerprint)
    if tier == TIER_DELEGATED and not root_ratified:
        return (TIER_PROPOSED,
                "marked ratified but the latest attestation is not root-signed - "
                "treated as proposed until the root signs it")
    return (tier, why)


# Corroboration tiers for whether a work resembles an identity's body of work.
# These are a PROXY, never proof - the words are kept apart, as everywhere here.
CORROBORATED = "CORROBORATED"      # resemblance at/above the recognition line
WEAK = "WEAK"                      # some resemblance, below the line
UNCORROBORATED = "UNCORROBORATED"  # no resemblance, or no corpus to compare


@dataclass
class IdentityCorroboration:
    """How strongly a candidate work corroborates an identity - a proxy, not proof."""

    identity_id: str
    signal: float              # strongest resemblance to the identity's own corpus
    corpus_size: int           # how many of the identity's works it was compared to
    closest_id: str | None
    threshold: float

    @property
    def tier(self) -> str:
        if self.corpus_size == 0 or self.signal <= 0:
            return UNCORROBORATED
        return CORROBORATED if self.signal >= self.threshold else WEAK

    @property
    def verdict(self) -> str:
        if self.corpus_size == 0:
            return f"UNCORROBORATED - no works on record under {self.identity_id}"
        if self.tier == CORROBORATED:
            return (f"CORROBORATED - consistent with {self.identity_id}'s body of "
                    f"work (resemblance {self.signal:.2f} >= {self.threshold:.2f}) - a "
                    f"proxy for attribution, never proof of authorship")
        if self.tier == WEAK:
            return (f"WEAK - some resemblance to {self.identity_id} "
                    f"({self.signal:.2f} < {self.threshold:.2f}); not enough to corroborate")
        return f"UNCORROBORATED - no resemblance to {self.identity_id}'s corpus"


def corroborate_identity(
    text: str,
    ledger: Ledger,
    identity: "Identity | str | None" = None,
    *,
    root: str | Path = ".",
    threshold: float = RECOGNITION_THRESHOLD,
) -> IdentityCorroboration:
    """The system's *own* read on whether a work belongs to an identity.

    This is the corroboration half of mutual identity: not the person asserting
    "this is mine", but the framework independently recognising the work as
    consistent with the identity's **own imprinted corpus**. It reuses the exact
    fingerprint/MinHash recognition the framework already applies to works (and the
    same authored, calibrated `RECOGNITION_THRESHOLD` - no new threshold liability),
    scoped to the works authored under the identity's registered names.

    Three commitments keep it open, neutral and safe - the boundary the rest of the
    framework draws (Steps 15, 39, 40):

      * **Proxy, never proof.** Resemblance corroborates attribution; the only proof
        of identity is a custody signature. "corroborate" and "proof" stay apart.
      * **Places the work, never the person.** It scores a work's resemblance to a
        *published* corpus the person themselves imprinted (opt-in, self-owned); it
        does not model, rank or profile a human.
      * **Descriptive, never a gate.** A low signal withholds corroboration; it
        never bars a commit or a person.

    Portable by construction: pass any identity (or rely on the on-disk binding), so
    the framework stays a drop-in backing for whoever runs it, wired to no one.
    """
    if isinstance(identity, Identity):
        ident_obj = identity
    elif isinstance(identity, str):
        disk = Identity.read(root)
        ident_obj = disk if (disk and disk.id == identity) else Identity(
            id=identity, names=[identity]
        )
    else:
        ident_obj = Identity.read(root)
        if ident_obj is None:
            raise ValueError(
                "no identity given and no authorship_identity.json on disk"
            )

    names = set(ident_obj.names) or {ident_obj.id}
    fp = fingerprint(text)
    corpus = [r for r in ledger.records
              if r.kind not in NON_WORK_KINDS and r.author in names]
    best = 0.0
    closest = None
    for r in corpus:
        exact = (fp.content_hash == r.content_hash
                 or fp.normalized_hash == r.normalized_hash)
        sim = 1.0 if exact else jaccard(tuple(fp.signature), tuple(r.signature))
        if sim > best:
            best, closest = sim, r.id
    return IdentityCorroboration(
        identity_id=ident_obj.id,
        signal=round(best, 4),
        corpus_size=len(corpus),
        closest_id=closest,
        threshold=threshold,
    )


# git's signature-status codes (`%G?`): a valid signature, and the bad-key states.
_GOOD_SIG = frozenset({"G", "U"})        # good signature (U = good, validity unknown)
_BADKEY_SIG = frozenset({"X", "Y", "R"})  # good signature but expired/revoked key


@dataclass
class CommitVerification:
    """Where a commit's *actual* signature places it against an identity binding."""

    commit: str
    sig_status: str               # git %G? : G/U/B/X/Y/R/E/N
    signing_fingerprint: str | None
    committer_email: str | None
    tier: str                     # KEY-VERIFIED / DELEGATED / PROPOSED / UNATTESTED / BROKEN
    email_matches: bool
    detail: str

    @property
    def summary(self) -> str:
        em = "committer email bound" if self.email_matches else "committer email not bound"
        return (f"commit {self.commit[:12] or '?'}: {self.tier} "
                f"(git sig '{self.sig_status}') - {self.detail} [{em}]")


def classify_commit(
    identity: Identity,
    *,
    sig_status: str,
    commit: str = "",
    signing_fingerprint: str | None = None,
    committer_email: str | None = None,
    root_ratified: bool = False,
) -> CommitVerification:
    """Bridge a git commit's real signature to the identity's verification tiers.

    git tells us whether the signature is valid (`sig_status`) and which key made it
    (`signing_fingerprint`); the binding tells us *which stream* that key is. The two
    compose: a valid signature by a root key is `KEY-VERIFIED`, by a ratified cloud
    key `DELEGATED`, by an unratified one `PROPOSED`, by a key not bound here
    `UNATTESTED`; a bad/expired/revoked signature is `BROKEN`; no signature is
    `UNATTESTED`. This is the bridge the whole identity arc was built toward - it
    answers, per commit, "is this verifiably mine, and through which stream?"
    """
    email_matches = bool(committer_email and committer_email in set(identity.emails))

    def cv(tier: str, detail: str) -> CommitVerification:
        return CommitVerification(
            commit, sig_status, signing_fingerprint, committer_email,
            tier, email_matches, detail,
        )

    if sig_status == "N":
        return cv(TIER_UNATTESTED, "commit carries no signature")
    if sig_status == "B":
        return cv(TIER_BROKEN, "bad signature - does not verify")
    if sig_status in _BADKEY_SIG:
        return cv(TIER_BROKEN, "signature made by an expired or revoked key")
    if sig_status == "E":
        return cv(TIER_UNATTESTED, "signature present but its key is unavailable to verify here")
    if sig_status not in _GOOD_SIG:
        return cv(TIER_UNATTESTED, f"unrecognised git signature status '{sig_status}'")
    if not signing_fingerprint:
        return cv(TIER_UNATTESTED, "valid signature but git reported no key fingerprint")

    tier, why = effective_tier(identity, signing_fingerprint, root_ratified=root_ratified)
    detail = f"valid signature; {why}"
    if committer_email and not email_matches:
        detail += f"; note: committer email {committer_email} is not bound to this identity"
    return cv(tier, detail)


def unified_session_key(identity: Identity) -> Key | None:
    """The identity's unified web-session key - the delegated cloud key that all of
    its web sessions sign under. The hub that links one account-holder's whole
    constellation of sessions to one identifier. (The first cloud/delegated key.)"""
    for k in identity.keys:
        if k.role == ROLE_DELEGATED and k.stream == STREAM_CLOUD:
            return k
    return None


@dataclass
class ConstellationMember:
    """One web session in the constellation, with how far its attestation verifies."""

    session_ref: str
    account: str
    issued_at: str
    resolved: bool | None        # session attestation verification (True/False/None)
    issuer: str | None = None


@dataclass
class Constellation:
    """All web sessions that roll up to one unified identifier and its cloud key."""

    identity_id: str
    accounts: list[str]
    unified_key: str | None      # the unified web-session (cloud) key fingerprint
    members: list[ConstellationMember] = field(default_factory=list)

    @property
    def verified(self) -> int:
        return sum(1 for m in self.members if m.resolved is True)

    @property
    def summary(self) -> str:
        key = self.unified_key or "(none yet)"
        head = (
            f"constellation of {self.identity_id}: {len(self.members)} web "
            f"session(s) under unified key {key}\n"
            f"  accounts: {', '.join(self.accounts) or '(none)'}  |  "
            f"{self.verified} attestation(s) issuer-verified"
        )
        for m in self.members:
            mark = {True: "verified", False: "broken", None: "unverified"}[m.resolved]
            head += f"\n  - {m.session_ref}  [{m.account}]  {m.issued_at}  ({mark})"
        return head


def constellation(identity: Identity, sessions) -> Constellation:
    """Link an identity's accounts and unified cloud key to all its web sessions.

    A session belongs to the constellation when it names this identity, an account
    bound to it, or its unified web-session key - so the many ephemeral sessions of
    one person resolve to one identifier. Descriptive and neutral: it *rolls up*
    sessions the person has attested; it does not track, profile, or locate anyone.
    Each member carries only how far its own attestation verifies - never more.
    """
    from .sessions import verify_attestation

    accounts = set(identity.accounts)
    key_fprs = {k.fingerprint for k in identity.keys}
    unified = unified_session_key(identity)
    members: list[ConstellationMember] = []
    for att in sessions:
        belongs = (
            (att.identity and att.identity == identity.id)
            or (att.account in accounts)
            or (att.key_fingerprint and att.key_fingerprint in key_fprs)
        )
        if not belongs:
            continue
        members.append(ConstellationMember(
            session_ref=att.session_ref,
            account=att.account,
            issued_at=att.issued_at,
            resolved=verify_attestation(att).resolved,
            issuer=att.issuer,
        ))
    members.sort(key=lambda m: m.issued_at)
    return Constellation(
        identity_id=identity.id,
        accounts=sorted(accounts),
        unified_key=unified.fingerprint if unified else None,
        members=members,
    )
