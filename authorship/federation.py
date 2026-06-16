"""Federation: compare your record against someone else's.

The framework is an open backing many people can keep. Federation is how two such
records meet: given your ledger and another's, it finds the artifacts you **share**
(same content), what is **unique** to each, and - the load-bearing case -
**contested** artifacts: the same content recorded by *different authors*, where
priority decides "this was mine first".

Priority here is by each ledger's own `recorded_at` - a self-reported clock, so it
is a heuristic, not a verdict. A hard cross-party priority needs a shared external
witness (both records anchored to the same public timeline, e.g. OpenTimestamps or
a common git history); federation surfaces the conflict and the claimed times so a
human - or that external anchor - can settle it. Honest about its own limit, like
everything here. Pure standard library.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .ledger import Ledger, NON_WORK_KINDS


@dataclass
class SharedItem:
    content_hash: str
    local_id: str
    remote_id: str
    local_author: str
    remote_author: str
    local_at: str
    remote_at: str

    @property
    def contested(self) -> bool:
        """Same content, different authors - a cross-party authorship dispute."""
        return self.local_author != self.remote_author

    @property
    def first(self) -> str:
        if self.local_at < self.remote_at:
            return "local"
        if self.remote_at < self.local_at:
            return "remote"
        return "tie"


@dataclass
class FederationDiff:
    shared: list[SharedItem] = field(default_factory=list)
    only_local: list[str] = field(default_factory=list)
    only_remote: list[str] = field(default_factory=list)

    @property
    def contested(self) -> list[SharedItem]:
        return [s for s in self.shared if s.contested]

    @property
    def summary(self) -> str:
        lines = [
            f"shared: {len(self.shared)} artifact(s) "
            f"({len(self.contested)} contested), "
            f"only-local: {len(self.only_local)}, only-remote: {len(self.only_remote)}",
        ]
        for s in self.contested:
            winner = (
                "claimed first locally" if s.first == "local"
                else "claimed first remotely" if s.first == "remote"
                else "claimed at the same time"
            )
            lines.append(
                f"  contested {s.content_hash[:12]}..: "
                f"local {s.local_author}@{s.local_at} vs "
                f"remote {s.remote_author}@{s.remote_at} -> {winner}"
            )
        return "\n".join(lines)


def _earliest_by_hash(ledger: Ledger) -> dict[str, "object"]:
    """First (earliest-recorded) work per content hash."""
    out: dict[str, object] = {}
    for r in ledger.records:
        if r.kind in NON_WORK_KINDS:
            continue
        if r.content_hash not in out:
            out[r.content_hash] = r
    return out


def federate(local: Ledger, remote: Ledger) -> FederationDiff:
    """Compare two ledgers by artifact content; surface overlaps and conflicts."""
    L = _earliest_by_hash(local)
    R = _earliest_by_hash(remote)

    shared = [
        SharedItem(
            content_hash=h,
            local_id=L[h].id, remote_id=R[h].id,
            local_author=L[h].author, remote_author=R[h].author,
            local_at=L[h].recorded_at, remote_at=R[h].recorded_at,
        )
        for h in sorted(set(L) & set(R))
    ]
    only_local = sorted(L[h].id for h in (set(L) - set(R)))
    only_remote = sorted(R[h].id for h in (set(R) - set(L)))
    return FederationDiff(shared=shared, only_local=only_local, only_remote=only_remote)
