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

from .fingerprint import Fingerprint, fingerprint
from .provenance import SOURCE_AUTHOR

GENESIS_HASH = "0" * 64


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
    schema_version: int = 2
    created_claimed: str | None = None   # author-stated creation date (unverified)
    external_anchor: str | None = None   # git SHA / TSA token / URL, if any
    prev_hash: str = GENESIS_HASH
    entry_hash: str = ""

    def payload(self) -> dict:
        """The hashed content of the record - everything except entry_hash."""
        d = asdict(self)
        d.pop("entry_hash")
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
        text: str,
        kind: str = "artifact",
        source: str = SOURCE_AUTHOR,
        source_actor: str | None = None,
        parents: list[str] | None = None,
        created_claimed: str | None = None,
        external_anchor: str | None = None,
        recorded_at: str | None = None,
    ) -> AuthorshipRecord:
        """Fingerprint `text` and append a new authorship record to the chain.

        `recorded_at` is injectable only so tests can be deterministic; in
        normal use it defaults to now() in UTC.
        """
        fp: Fingerprint = fingerprint(text)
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
            created_claimed=created_claimed,
            external_anchor=external_anchor,
            prev_hash=self.head_hash,
        )
        record.entry_hash = record.compute_hash()
        self.records.append(record)
        self._append_to_file(record)
        return record

    def _append_to_file(self, record: AuthorshipRecord) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(asdict(record), separators=(",", ":")) + "\n")

    def verify(self) -> ChainVerification:
        """Recompute the chain and report the first broken link, if any."""
        prev = GENESIS_HASH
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
            prev = rec.entry_hash
        return ChainVerification(ok=True, n_records=len(self.records))
