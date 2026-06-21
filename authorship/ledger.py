"""The authorship ledger: who authored what, when - made tamper-evident.

This is the "system that documents original authorship with time stamps". It
is an **append-only, hash-chained log**. Each record stores the artifact's
fingerprint, the claimed author, and two timestamps, and binds itself to the
record before it via `prev_hash`. Changing or reordering any past entry
changes its `entry_hash`, which breaks every link after it - so `verify()`
can detect tampering even though the file is plain text.

Honesty about what a timestamp proves (the framework's own anti-Goodhart rule
applied to itself):

  * `recorded_at` is when *this system* saw the artifact. The hash chain makes
    it tamper-evident **relative to the other entries** - you cannot backdate
    one record without rewriting the whole tail of the ledger.
  * It is **not**, on its own, proof of absolute wall-clock time. A local
    clock can lie. For that you anchor the chain to something external whose
    time you do not control: commit the ledger to git (its commit graph is an
    independent witness), or attach an RFC-3161 / OpenTimestamps token via the
    `external_anchor` field. The ledger records the claim; the anchor is what
    upgrades the claim toward proof.

`created_claimed` is the author's own stated creation date - an unverified
assertion, kept separate from `recorded_at` so the two are never confused.

Pure standard library; the ledger persists as JSON Lines (one record per line).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .fingerprint import Fingerprint, fingerprint, fingerprint_bytes
from .provenance import SOURCE_AUTHOR

GENESIS_HASH = "0" * 64

# Some records are metadata *about* works rather than works themselves: a
# retraction withdraws one, a contradiction disputes two, an identity claim binds
# a person to their keys. Recognition, novelty, alignment, coherence and the held
# set all exclude these "non-work" records.
RETRACTION_KIND = "retraction"
CONTRADICTION_KIND = "contradiction"
IDENTITY_KIND = "identity"
NON_WORK_KINDS = frozenset({RETRACTION_KIND, CONTRADICTION_KIND, IDENTITY_KIND})


@dataclass
class AuthorshipRecord:
    """One immutable claim of authorship, chained to its predecessor."""

    id: str                     # stable slug/key for the artifact
    author: str                 # who *owns* it / holds priority ("is this mine?")
    title: str                  # human-readable name of the work
    content_hash: str
    normalized_hash: str
    signature: list[int]
    n_shingles: int
    recorded_at: str            # UTC ISO-8601, set by this system
    kind: str = "artifact"      # framework / document / reasoning / data / ...
    source: str = SOURCE_AUTHOR  # how it was produced: author vs mirror vs ...
    source_actor: str | None = None  # the producing agent (e.g. a model name)
    parents: list[str] = field(default_factory=list)  # lineage: ids it reflects
    license: str | None = None  # the rights axis: what others may do with it
    info_type: str | None = None  # the medium: code / image / message / data / ...
    stage: str | None = None      # transcription stage: entry / input / read / output / code
    element: str | None = None    # the logical element this is a stage-snapshot of
    schema_version: int = 5
    created_claimed: str | None = None   # author-stated creation date (unverified)
    external_anchor: str | None = None   # git SHA / TSA token / URL, if any
    public_key: str | None = None  # signer identity (hex); bound by the hash
    sig_alg: str | None = None     # signature algorithm, e.g. "ed25519"
    prev_hash: str = GENESIS_HASH
    entry_hash: str = ""
    author_signature: str = ""  # signs entry_hash; excluded from the hash payload

    def payload(self) -> dict:
        """The hashed content of the record.

        Excludes `entry_hash` (it *is* the hash) and `author_signature` (it
        *signs* the hash, so it cannot be an input to it). `public_key` stays in
        the payload, so the signer's identity is bound into the chain.
        """
        d = asdict(self)
        d.pop("entry_hash")
        d.pop("author_signature")
        return d

    def compute_hash(self) -> str:
        canonical = json.dumps(self.payload(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class ChainVerification:
    ok: bool
    n_records: int
    broken_at: int | None = None   # index of the first bad record, if any
    reason: str = ""
    signed: int = 0                # how many records carry a signature
    signatures_ok: bool = True     # all present signatures verified


@dataclass
class Ledger:
    """An append-only authorship ledger backed by a JSONL file."""

    path: Path
    records: list[AuthorshipRecord] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        self.records = self._load()

    def _load(self) -> list[AuthorshipRecord]:
        if not self.path.exists():
            return []
        out: list[AuthorshipRecord] = []
        for line in self.path.read_text().splitlines():
            line = line.strip()
            if line:
                out.append(AuthorshipRecord(**json.loads(line)))
        return out

    @property
    def head_hash(self) -> str:
        return self.records[-1].entry_hash if self.records else GENESIS_HASH

    def register(
        self,
        *,
        artifact_id: str,
        author: str,
        title: str,
        text: str = "",
        kind: str = "artifact",
        source: str = SOURCE_AUTHOR,
        source_actor: str | None = None,
        parents: list[str] | None = None,
        license: str | None = None,
        info_type: str | None = None,
        stage: str | None = None,
        element: str | None = None,
        data: bytes | None = None,
        created_claimed: str | None = None,
        external_anchor: str | None = None,
        recorded_at: str | None = None,
        signer=None,
    ) -> AuthorshipRecord:
        """Fingerprint the content and append a new authorship record to the chain.

        Content is `text` by default; pass `data` (raw bytes) for a non-text input
        such as an image, which is hashed for integrity with no recognition
        signature. If `signer` is given, the entry is signed.

        `recorded_at` is injectable only so tests can be deterministic; in
        normal use it defaults to now() in UTC.
        """
        fp: Fingerprint = fingerprint_bytes(data) if data is not None else fingerprint(text)
        record = AuthorshipRecord(
            id=artifact_id,
            author=author,
            title=title,
            content_hash=fp.content_hash,
            normalized_hash=fp.normalized_hash,
            signature=list(fp.signature),
            n_shingles=fp.n_shingles,
            recorded_at=recorded_at or datetime.now(timezone.utc).isoformat(),
            kind=kind,
            source=source,
            source_actor=source_actor,
            parents=list(parents) if parents else [],
            license=license,
            info_type=info_type,
            stage=stage,
            element=element,
            created_claimed=created_claimed,
            external_anchor=external_anchor,
            public_key=signer.public_key_hex if signer else None,
            sig_alg="ed25519" if signer else None,
            prev_hash=self.head_hash,
        )
        record.entry_hash = record.compute_hash()
        if signer is not None:
            record.author_signature = signer.sign(record.entry_hash)
        self.records.append(record)
        self._append_to_file(record)
        return record

    def _append_to_file(self, record: AuthorshipRecord) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(asdict(record), separators=(",", ":")) + "\n")

    def verify(self, expected_public_key: str | None = None) -> ChainVerification:
        """Recompute the chain, and check any signatures it carries.

        Pass `expected_public_key` to pin identity: a forger who re-signs a
        tampered chain under their *own* key is then rejected, because the key
        no longer matches the one you published.
        """
        from .signing import verify_signature

        prev = GENESIS_HASH
        signed = 0
        for i, rec in enumerate(self.records):
            if rec.prev_hash != prev:
                return ChainVerification(
                    ok=False, n_records=len(self.records), broken_at=i,
                    reason=f"record {i} ({rec.id}): prev_hash does not chain",
                )
            if rec.compute_hash() != rec.entry_hash:
                return ChainVerification(
                    ok=False, n_records=len(self.records), broken_at=i,
                    reason=f"record {i} ({rec.id}): contents altered after recording",
                )
            if rec.author_signature:
                signed += 1
                if expected_public_key and rec.public_key != expected_public_key:
                    return ChainVerification(
                        ok=False, n_records=len(self.records), broken_at=i,
                        reason=f"record {i} ({rec.id}): signed by an unexpected key",
                        signed=signed, signatures_ok=False,
                    )
                if not verify_signature(rec.public_key, rec.author_signature, rec.entry_hash):
                    return ChainVerification(
                        ok=False, n_records=len(self.records), broken_at=i,
                        reason=f"record {i} ({rec.id}): signature does not verify",
                        signed=signed, signatures_ok=False,
                    )
            prev = rec.entry_hash
        return ChainVerification(ok=True, n_records=len(self.records), signed=signed)
