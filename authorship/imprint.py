"""Imprint: the active recorder that ties the pieces into one workflow.

Two operations, both built on the existing fingerprint / ledger / recogniser /
novelty pieces:

  * `imprint(...)` - the act of pressing your information into the record. It
    assesses novelty *first* (so the receipt tells you whether you just recorded
    something new), checks provenance honesty, then appends a timestamped,
    hash-chained entry. This is the "this was mine first" act.

  * `attribute(text)` - the lookup. Given any artifact it answers the three
    questions in one report:
        Where did it come from?  -> closest imprint + that record's lineage
        Who is the source?       -> author vs mirror, from the matched record
        Is it new?               -> novelty against your corpus

`attribute` reads, `imprint` writes - so you can interrogate a stranger's text
without recording it, and record your own without first interrogating it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from pathlib import Path

from .fingerprint import jaccard
from .ledger import AuthorshipRecord, CONTRADICTION_KIND, Ledger, NON_WORK_KINDS
from .novelty import NoveltyAssessment, assess_novelty
from .licenses import at_least_as_restrictive, compose_license, normalize_license
from .mediatype import detect_info_type
from .provenance import SOURCE_AUTHOR, SOURCE_COLLABORATION, integrity_warnings
from .recognise import RECOGNITION_THRESHOLD, RecognitionResult, Recogniser
from .revocation import RETRACTION_KIND, resweep


@dataclass
class ImprintReceipt:
    """Proof of the act of recording, returned the moment it happens."""

    record: AuthorshipRecord
    novelty: NoveltyAssessment
    warnings: list[str] = field(default_factory=list)

    @property
    def summary(self) -> str:
        r = self.record
        head = (
            f"imprinted '{r.title}' as {r.author}'s ({r.source}) at "
            f"{r.recorded_at}\n  entry_hash {r.entry_hash}"
        )
        if self.warnings:
            head += "\n  provenance warnings:\n    - " + "\n    - ".join(self.warnings)
        return head + "\n  novelty: " + self.novelty.summary


@dataclass
class ProvenanceAnswer:
    """The three questions, answered together for one candidate artifact."""

    recognition: RecognitionResult
    novelty: NoveltyAssessment
    source: str | None            # who is the source, if recognised
    source_actor: str | None
    owner: str | None             # who holds priority, if recognised
    lineage: list[str] = field(default_factory=list)
    status: str = "active"        # active / retracted / tainted (resweep)

    @property
    def report(self) -> str:
        lines = [
            "Where did it come from? "
            + (
                f"{self.recognition.best.author}'s '{self.recognition.best.title}'"
                + (f", reflecting {self.lineage}" if self.lineage else "")
                if self.recognition.best
                else "no match in the record"
            ),
            "Who is the source?      "
            + (
                f"{self.owner} (produced as: {self.source})"
                if self.source
                else "unattributed - not in the record"
            ),
            "Is it new?              " + self.novelty.summary,
            "Mine first?             " + self.recognition.verdict,
            "Still trustworthy?      " + self.status.upper(),
        ]
        return "\n".join(lines)


class Imprinter:
    """An active recorder over a single ledger."""

    def __init__(self, ledger: Ledger, accrual_log: str | Path | None = None):
        self.ledger = ledger
        self.recogniser = Recogniser(ledger)
        # When set, every imprint auto-records an accrual snapshot for the new
        # piece AND every existing piece whose alignment just changed - so the
        # accrual log fills itself as the corpus grows, no manual step needed.
        self.accrual_log = accrual_log

    @staticmethod
    def _overlaps(a: AuthorshipRecord, b: AuthorshipRecord) -> bool:
        return (
            a.content_hash == b.content_hash
            or a.normalized_hash == b.normalized_hash
            or jaccard(tuple(a.signature), tuple(b.signature)) >= RECOGNITION_THRESHOLD
        )

    def _auto_snapshot(self, record: AuthorshipRecord) -> None:
        """Snapshot the alignment of every piece this imprint affected."""
        if not self.accrual_log:
            return
        from .accrual import snapshot  # local import: accrual depends on alignment

        affected: set[str] = set()
        if record.kind in NON_WORK_KINDS:
            affected.update(record.parents)          # retracted/disputed targets collapse
        else:
            affected.add(record.id)                  # the new piece's baseline
            affected.update(record.parents)          # ancestors gained a descendant
            for other in self.ledger.records:        # pieces this one corroborates
                if other.kind in NON_WORK_KINDS or other.id == record.id:
                    continue
                if other.author != record.author and self._overlaps(record, other):
                    affected.add(other.id)
        for rid in sorted(affected):
            try:
                snapshot(rid, self.ledger, self.accrual_log)
            except KeyError:
                pass

    def imprint(
        self,
        *,
        text: str = "",
        author: str,
        title: str,
        artifact_id: str,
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
    ) -> ImprintReceipt:
        """Record `text` into the chain and return a receipt with its novelty.

        Pass `signer` (a `signing.Signer`) to sign the entry, making it provably
        yours rather than merely present.
        """
        novelty = assess_novelty(text, self.ledger)
        warnings = integrity_warnings(
            source, source_actor=source_actor, parents=parents
        )
        record = self.ledger.register(
            artifact_id=artifact_id,
            author=author,
            title=title,
            text=text,
            kind=kind,
            source=source,
            source_actor=source_actor,
            parents=parents,
            license=normalize_license(license) if license else None,
            info_type=info_type,
            stage=stage,
            element=element,
            data=data,
            created_claimed=created_claimed,
            external_anchor=external_anchor,
            recorded_at=recorded_at,
            signer=signer,
        )
        self._auto_snapshot(record)
        return ImprintReceipt(record=record, novelty=novelty, warnings=warnings)

    def derive(
        self,
        *,
        text: str,
        author: str,
        title: str,
        artifact_id: str,
        parents: list[str],
        source: str = SOURCE_COLLABORATION,
        source_actor: str | None = None,
        kind: str = "derivation",
        license: str | None = None,
        signer=None,
        recorded_at: str | None = None,
    ) -> ImprintReceipt:
        """Imprint NEW work built on already-cleared parents - the affirmative
        half of integrity: protect expansion without hindering it.

        Enforces the expansion rules so a derivation cannot launder away its
        origins: parents must be named (attribution) and must already be in the
        ledger (you cannot derive from un-cleared inputs); the derivative's
        license is composed from the parents' (it may not be more permissive than
        its strictest parent). The lineage is carried on the record, and the
        receipt's novelty tells you how much is genuinely new versus inherited.
        """
        if not parents:
            raise ValueError("a derivation must name its parents (attribution)")
        by_id = {r.id: r for r in self.ledger.records}
        missing = [p for p in parents if p not in by_id]
        if missing:
            raise ValueError(f"cannot derive from un-imprinted parents: {missing}")

        # Compose the rights axis: the derivative inherits the strictest parent
        # license (copyleft propagates, unknown stays most-restrictive). An
        # explicit license may only tighten it, never relax it.
        composed = compose_license([by_id[p].license for p in parents])
        if license is None:
            license = composed
        elif composed is not None and not at_least_as_restrictive(license, composed):
            raise ValueError(
                f"derivative license {license!r} is more permissive than its "
                f"parents' composed license {composed!r}"
            )

        return self.imprint(
            text=text,
            author=author,
            title=title,
            artifact_id=artifact_id,
            kind=kind,
            source=source,
            source_actor=source_actor,
            parents=parents,
            license=license,
            signer=signer,
            recorded_at=recorded_at,
        )

    def attribute(self, text: str) -> ProvenanceAnswer:
        """Answer where it came from, who the source is, and whether it's new."""
        recognition = self.recogniser.recognise(text)
        novelty = assess_novelty(text, self.ledger)

        source = source_actor = owner = None
        lineage: list[str] = []
        status = "active"
        if recognition.best is not None and recognition.tier in ("VERBATIM", "RECOGNISED"):
            matched = next(
                (r for r in reversed(self.ledger.records)
                 if r.id == recognition.best.record_id),
                None,
            )
            if matched is not None:
                source = matched.source
                source_actor = matched.source_actor
                owner = matched.author
                lineage = matched.parents
                status = resweep(self.ledger).status(matched.id)

        return ProvenanceAnswer(
            recognition=recognition,
            novelty=novelty,
            source=source,
            source_actor=source_actor,
            owner=owner,
            lineage=lineage,
            status=status,
        )

    def retract(
        self,
        *,
        target_id: str,
        author: str,
        reason: str,
        signer=None,
        recorded_at: str | None = None,
    ) -> ImprintReceipt:
        """Append a retraction against `target_id` (which must already exist).

        The retraction is itself a chained, attributable record - so a withdrawal
        is as tamper-evident and accountable as the original imprint. Run
        `revocation.resweep` afterwards to see what the retraction taints.
        """
        if target_id not in {r.id for r in self.ledger.records}:
            raise ValueError(f"cannot retract unknown record: {target_id}")
        return self.imprint(
            text=reason,
            author=author,
            title=f"Retraction of {target_id}",
            artifact_id=f"retraction:{target_id}",
            kind=RETRACTION_KIND,
            source=SOURCE_AUTHOR,
            parents=[target_id],
            signer=signer,
            recorded_at=recorded_at,
        )

    def dispute(
        self,
        *,
        a_id: str,
        b_id: str,
        author: str,
        reason: str,
        signer=None,
        recorded_at: str | None = None,
    ) -> ImprintReceipt:
        """Append a contradiction between two existing pieces - a declared fork.

        Unlike a retraction (which withdraws one piece), a contradiction *contests*
        two: while it stands, neither is definitively held - they drop out of the
        coherent picture and their alignment truth collapses - until a human
        resolves the fork (retract one, or retract the contradiction). It is a
        chained, attributable record, so who disputed what, and when, is provable.
        """
        if a_id == b_id:
            raise ValueError("a contradiction needs two distinct records")
        ids = {r.id for r in self.ledger.records}
        missing = [x for x in (a_id, b_id) if x not in ids]
        if missing:
            raise ValueError(f"cannot dispute unknown record(s): {missing}")
        return self.imprint(
            text=reason,
            author=author,
            title=f"Contradiction: {a_id} vs {b_id}",
            artifact_id=f"contradiction:{a_id}:{b_id}",
            kind=CONTRADICTION_KIND,
            source=SOURCE_AUTHOR,
            parents=[a_id, b_id],
            signer=signer,
            recorded_at=recorded_at,
        )

    def transcribe(
        self,
        *,
        element: str,
        stage: str,
        author: str,
        text: str = "",
        data: bytes | None = None,
        info_type: str | None = None,
        name: str = "",
        source: str = SOURCE_AUTHOR,
        signer=None,
        recorded_at: str | None = None,
    ) -> ImprintReceipt:
        """Snapshot an element at one stage of its journey through the system.

        Each call records the element's content (text or raw bytes) as it is at a
        stage (entry / input / read / output / code / ...), tagged with its
        information type and chained to the element's previous stage - so the whole
        transcription, and the form at every step, is documented and tamper-evident.
        """
        if info_type is None:
            payload = data if data is not None else (text or "").encode("utf-8")
            info_type = detect_info_type(name, payload)
        prior = [r for r in self.ledger.records if r.element == element]
        parents = [prior[-1].id] if prior else []
        seq = len(prior)
        return self.imprint(
            text=text,
            data=data,
            author=author,
            title=f"{element} [{stage}]",
            artifact_id=f"{element}@{stage}#{seq}",
            kind="transcript",
            source=source,
            info_type=info_type,
            stage=stage,
            element=element,
            parents=parents,
            signer=signer,
            recorded_at=recorded_at,
        )
