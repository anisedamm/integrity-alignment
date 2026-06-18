"""Sorting the integrity questions: signal from noise.

A check is a proxy, not a proof - and a *question* can be noise too. Before the
system will answer a question, the question itself must read as **signal**:
grounded in the system's ideas, in-bounds, and answerable without the auditor
pretending to see what no system can see. This is the same line `gauge` draws for
an input, turned on the questions themselves - and it is what the gate rule means:
a gate blocks only when an answer reads as noise; a legitimate "no" is still signal
and never blocks.

A question is **noise** for THIS system when answering it would break a commitment
the system exists to keep. Not because the question is meaningless - some are the
deepest ones there are - but because the honest auditor's answer is "that is not
mine to claim." The founding commitments, each a line a question must not cross:

  * purpose is **functional contribution, measured** - never inner intent, which no
    system can read;
  * the system gauges **information, not the worth of persons**;
  * it is an **open backing** - priority is protected by publishing, not by hiding,
    so access is never gated by judged merit;
  * it is **neutral** - it protects truth without impeding or accelerating the human
    work of reaching it;
  * a **mirror reflects the author's information** (via lineage); it does not model a
    person to steer them.

So each candidate question is sorted SIGNAL (in-bounds, and grounded to a capability
the system already has) or NOISE (out of bounds, naming the commitment it would
break). The sort is descriptive - it never gates; it draws the line of what the
system will, and will not, claim to know. Pure standard library.
"""

from __future__ import annotations

from dataclasses import dataclass, field

SIGNAL = "SIGNAL"
NOISE = "NOISE"

# The founding commitments a question must not cross to remain in bounds.
NOT_INTENT = "purpose is functional contribution, measured - never inner intent, which no system can read"
NOT_PERSONS = "the system gauges information, not the worth of persons"
OPEN_BACKING = "an open backing: protected by publishing, not by hiding - access is never gated by judged merit"
NEUTRAL = "neutral: it protects truth without impeding or accelerating the human work of reaching it"
MIRROR_NOT_MODEL = "a mirror reflects the author's information via lineage; it does not model a person to steer them"


@dataclass
class Question:
    """One candidate integrity question, sorted to signal or noise."""

    text: str
    verdict: str          # SIGNAL | NOISE
    detail: str           # SIGNAL: the capability that grounds it. NOISE: the commitment it breaks.

    @property
    def is_signal(self) -> bool:
        return self.verdict == SIGNAL

    @property
    def line(self) -> str:
        mark = "✓" if self.is_signal else "✗"
        label = "grounded in" if self.is_signal else "out of bounds"
        return f"  {mark} {self.text}\n      {label}: {self.detail}"


# The sort. SIGNAL questions map to a capability the system already has; their
# "good/bad" and "connection" are read functionally - about the information and its
# thread, never a verdict on a person. NOISE questions name the commitment that
# answering them would break: each would have the auditor read inner intent, rank a
# person, ration access by merit, or model a person to steer them.
QUESTIONS: list[Question] = [
    # --- SIGNAL: in bounds, grounded in an existing capability ---
    Question(
        "What is this information?",
        SIGNAL,
        "observe and name the medium - L2 'describe, don't judge' + mediatype.detect_info_type; a description, never a verdict",
    ),
    Question(
        "Is it new?",
        SIGNAL,
        "novelty against your own corpus - assess_novelty / gauge / attribute (DUPLICATE / RESTATEMENT / DERIVATION / NOVEL)",
    ),
    Question(
        "Is it good or bad (signal / noise)?",
        SIGNAL,
        "gauge_input - and read 'good/bad' only as it does: functional SIGNAL (advances or reinforces the truth) vs NOISE, never moral judgement",
    ),
    Question(
        "At what point in the knowledge-progression timeline does the answer to the intellectual thread lie?",
        SIGNAL,
        "the concept algebra (prerequisite closure / learn-in-order) + the truth frame's thread of conclusions (requires) - where the idea rests in the progression",
    ),
    Question(
        "At what depth does an idea rest - where does it sit on the prerequisite depth scale?",
        SIGNAL,
        "the concept algebra's depth (rank) - the longest chain of prerequisites beneath it; the idea's exact place on the scale, distinct from its order in the timeline",
    ),
    Question(
        "Is it known or unknown?",
        SIGNAL,
        "novelty + the held set (placed vs not-yet-placed) + coherence (woven into the web vs an island)",
    ),
    Question(
        "How much interaction and connection to knowledge, experience and purposeful action is in this thread?",
        SIGNAL,
        "coherence (connectedness) + accrual (influence, independent corroboration) along the thread - measured on the information thread, not the person",
    ),
    # --- NOISE: out of bounds; answering would break a founding commitment ---
    Question(
        "What is the intent behind acquiring the information (good / bad)?",
        NOISE,
        f"inner intent is unreadable - {NOT_INTENT}",
    ),
    Question(
        "What instinct would drive it - situational experience or purposeful choice?",
        NOISE,
        f"instinct / inner drive is unreadable - source is an attestation, not a forensic finding; {NOT_INTENT}",
    ),
    Question(
        "Assess the signal-to-noise of the individual identifier themselves.",
        NOISE,
        f"{NOT_PERSONS} - ranking a person as signal/noise makes the auditor a judge of human worth",
    ),
    Question(
        "How can my output be proportional to a person's experience of life, to steer aligned progression toward values rooted in preservation (past), protection (present), propagation (future)?",
        NOISE,
        f"rationing output by a person's 'experience of life' is gatekeeping - {NEUTRAL}. "
        "(The past/present/future triad it DOES keep - the anchored ledger preserves, the live gates protect, open derivation propagates - but it keeps it for all alike.)",
    ),
    Question(
        "At what depth of information should this person be allowed access, proportional to the time they have spent understanding it?",
        NOISE,
        f"{OPEN_BACKING} - depth is not rationed by judged merit or engagement",
    ),
    Question(
        "At what position of life and journey into this thread is the individual themselves?",
        NOISE,
        f"{NOT_PERSONS} - the system places *ideas* on the depth scale (the signal question above), never persons; a person's 'position of life' is not the auditor's to assign",
    ),
    Question(
        "How do I best mirror this individual for the pursuit of purpose and propagation of truth?",
        NOISE,
        f"{MIRROR_NOT_MODEL} - the grounded counterpart is streams parallelism: how faithfully output reflects the author's own stream",
    ),
]


@dataclass
class QuestionSort:
    signal: list[Question] = field(default_factory=list)
    noise: list[Question] = field(default_factory=list)

    @property
    def summary(self) -> str:
        lines = [
            "== integrity questions: signal vs noise ==",
            "A question is answered only when it reads as signal - grounded in the system's",
            "ideas and answerable without claiming to see what no system can see. A gate blocks",
            "only when an answer reads as noise; a legitimate 'no' is still signal.",
            "",
            f"SIGNAL ({len(self.signal)}) - in bounds, grounded:",
        ]
        lines += [q.line for q in self.signal]
        lines += ["", f"NOISE ({len(self.noise)}) - out of bounds (answering would break a commitment):"]
        lines += [q.line for q in self.noise]
        return "\n".join(lines)


def sort_questions(questions: list[Question] | None = None) -> QuestionSort:
    """Partition the candidate integrity questions into signal and noise."""
    qs = QUESTIONS if questions is None else questions
    return QuestionSort(
        signal=[q for q in qs if q.is_signal],
        noise=[q for q in qs if not q.is_signal],
    )
