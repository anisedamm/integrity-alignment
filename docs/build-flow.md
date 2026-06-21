# Build flow — the reasoning, recorded step by step as it was built

This is a **living build journal**. The other two flow documents explain why the
designs are shaped as they are; this one records *how the system was built, in
order*, so the reasoning is imprinted alongside the code and travels with it.

It is meant to grow. Each time a framework or capability is added, append a
numbered step here, then imprint this file (`kind: reasoning`) so the chain holds
a timestamped record of the thinking, not only the result. The reasoning is part
of the intellectual property; this is where it is kept.

> How to keep this running alongside the work:
> ```bash
> # after appending a step below
> python -m authorship imprint docs/build-flow.md \
>     --author "anise.damm" --title "Build flow" --id build-flow \
>     --kind reasoning --source collaboration --actor claude --parents information-framework
> python -m authorship manifest --out MANIFEST.md
> ```

---

## Step 0 — The spine we inherited (PR #1)

The repository already held one thesis: **a check is a proxy, not a proof**, and
the honest move is to keep watching the gap between the proxy and the goal. The
data pipeline expressed it in three layers (integrity / observation / alignment).
Everything below is that same spine, turned from *data* toward *authorship*.

## Step 1 — Recognition + a timestamped ledger (first authorship pass)

The first authorship build separated three signals so a weaker one could never
borrow a stronger one's authority:

- **integrity** — a content hash; exact, unforgeable. *Proof.*
- **recognition** — a MinHash similarity over 3-word shingles; survives
  paraphrase. *A proxy for authorship, never proof.*
- **authorship + time** — a hash-chained, timestamped ledger; `verify()` catches
  any later edit. *Order is proof; absolute time only as good as its anchor.*

Decision that mattered: keep the words "proof" and "proxy" apart in the output,
so a similarity score can never read as a verdict on who authored something.

## Step 2 — The four questions this system must answer

Your goal — "this was mine first", an active recorder, protect-but-don't-hide —
decomposed into four questions, each mapped to a mechanism we already had a piece
of:

| Question | Mechanism | Built in |
|----------|-----------|----------|
| Is this mine, and mine first? | hash-chained ledger + published manifest | Step 1 + Step 5 |
| Where did it come from? | lineage (`parents`) + recogniser match | Step 3 |
| Who is the source? | the **source** axis: author vs mirror | Step 3 |
| Is it new information? | novelty vs your own corpus | Step 4 |

## Step 3 — Two axes: `author` (owns it) vs `source` (produced it)

The load-bearing idea for "distinguish a mirror (Claude) from its author (you)".
A model can *produce* a sentence without being the *source* of the idea. So the
ledger record carries two separate axes:

- `author` — who **owns** it and holds priority. ("Is this mine?")
- `source` — how it was **produced**: `author` / `mirror` / `collaboration` /
  `external`.

The integrity rule (`provenance.py`): a reflecting source (`mirror`,
`collaboration`, `external`) must declare its **lineage** (`parents`) — the
author-information it reflects. A reflection that names no parent cannot be told
apart from an origination, so the recorder *warns* (never blocks — we do not hide
information) when that lineage is missing. `source` is an **attestation**, not a
forensic finding: no system can read finished text and prove which words a human
versus a model wrote. What we guarantee is that the attestation, once made, is
timestamped and immutable.

## Step 4 — Novelty: "is it new?" scoped honestly to your corpus

Novelty reuses the recogniser's fingerprints, so novelty and recognition are two
readings of one similarity, not two guesses. Four verdicts by how much is already
accounted for: DUPLICATE → RESTATEMENT → DERIVATION → NOVEL. The honest scope:
NOVEL means "new relative to *what you have imprinted*", never "new to the world".
That is exactly the claim you can actually stand behind, and it protects your
expansion without pretending to have searched all of human knowledge.

## Step 5 — Proof in the real world, without hiding the work

Priority is protected by **publication, not secrecy** (defensive publication —
the open counterpart to a patent's disclosure). `manifest.py` renders the whole
ledger into one shareable document whose load-bearing line is the **chain head
hash**: because every entry is chained, that single hash commits to the entire
history. Anchor *it* to a witness whose clock you do not control — commit the
manifest to git (its commit graph is an independent, dated witness), or stamp the
hash with OpenTimestamps / an RFC-3161 TSA — and the whole record becomes
provable "this existed, as mine, by this date" to a third party.

## Step 6 — The active recorder (`Imprinter`) ties it together

`imprint(...)` assesses novelty *first* (the receipt tells you whether you just
recorded something new), checks provenance honesty, then appends a timestamped,
chained entry. `attribute(text)` reads the record and answers all four questions
at once. Writing and reading are separate so you can interrogate a stranger's
text without recording it, and record your own without first interrogating it.

## Step 7 — Identity: proving a record is *yours*, not merely present

The chain proved a record exists and is untampered; it did not say *who* wrote
it. Ed25519 signatures close that gap: each entry is signed by your private key
and checked against your **published public key**, so "this is mine" becomes
provable to a third party.

Decisions that mattered:

- **No dependency.** The environment's `cryptography` was broken and `hashlib`
  was all we had — so the Ed25519 primitive is the vendored RFC 8032 reference
  (`_ed25519.py`), keeping the package pure-stdlib. Validated against the RFC's
  own Test 1 vector plus round-trip / tamper / wrong-key tests.
- **What the signature signs.** It signs the `entry_hash` (which already binds
  all content, provenance and chain position). The `public_key` is folded *into*
  the hashed payload, so identity is chained; the `author_signature` is excluded
  from that payload, because it cannot be an input to the hash it signs.
- **Pin the identity.** A forger can re-sign a tampered chain under *their own*
  key. The defence is to verify against the public key you **published** (in the
  manifest / external anchor), not whatever key the file now carries -
  `verify(expected_public_key=...)` rejects a record "signed by an unexpected
  key". This is the same anti-Goodhart move: trust the proxy (a valid signature)
  only as far as it is pinned to the target (your known identity).
- **Key custody is the security model.** The private key is your identity; it is
  `.gitignore`d and never committed. The seed in this repo is left **unsigned on
  purpose** — the key must be generated and held by *you*, not by an ephemeral
  build. One-time setup: `python -m authorship keygen`, then imprint with
  `--sign`.

## Step 8 — Derivation: the affirmative half (protect expansion, don't hinder it)

Integrity must say *yes* to legitimate new knowledge, not only *no* to misuse. A
framework should be buildable on a framework. `Imprinter.derive` is that path: it
imprints new work that declares cleared **parents**, so building-on is
first-class.

It enforces just enough to stop a derivation laundering away its origins, and no
more (we do not hinder the science):
- parents must be **named** — attribution is not optional;
- parents must already be **in the ledger** — you cannot derive from un-cleared
  inputs;
- the lineage rides on the record, and the receipt's **novelty** reports how much
  is genuinely new versus inherited — so a derivation is neither mistaken for
  copying nor for pure origination.

This closes the loop with the alignment work: L3 measures whether green still
means integrity; the authorship ledger records *whose* integrity and *what it was
built on*; and derivation lets that record grow without the growth costing
attribution.

## Step 9 — The rights axis: license, enforced on derivation

Authorship answers *whose is it?*; a license answers *what may others do with
it?* - two independent axes. `licenses.py` makes the license a first-class field
and enforces one rule where it matters most, on `derive`:

> a derivative may not be more permissive than its strictest parent.

A small explicit restrictiveness lattice, three fail-safe principles: **unknown
is most-restrictive** (never silently relaxed), **share-alike propagates** (a
copyleft parent forces its license; two different copyleft terms surface as a
conflict), and otherwise **the strictest parent wins**. `derive` composes the
parents' licenses and refuses an explicit license that would relax the result -
so building on a work cannot launder away the rights attached to it. This is the
IP half of the original ask, sitting on the same lineage the derivation step
already records.

## Step 10 — Revocation & resweep: integrity over time

The record had no way to say "this is no longer trustworthy". Because the ledger
is append-only, a **retraction** is not an edit - it is a new chained record
pointing at its target (`kind="retraction"`), so a withdrawal is as
tamper-evident and attributable as the original imprint: you can prove who
retracted what, and when.

`resweep` then re-judges the whole ledger against the retractions on file - the
authorship analogue of the pipeline's re-gating sweep (the same record, re-judged
against current state, not re-ingested). A directly-retracted record is
**retracted**; anything transitively derived from it is **tainted**, because a
derivative cannot be cleaner than an ancestor that was withdrawn. `attribute` now
closes with "Still trustworthy?" so a lookup surfaces a retraction immediately,
and the taint rides the same `parents` lineage that licensing and derivation use.

## Step 11 — A review pass: bugs found and the system solidified

Running the whole system adversarially surfaced four issues, each fixed with a
regression test (the suite is the record):

- **Crash (governance):** `registry_l1_mismatches` did `list(None)` when a
  list-valued proxy (`score_in_range`) lacked a registry threshold. A
  `_threshold_matches` helper now reports the mismatch instead of raising.
- **Crash (L3):** `AuditConfig.from_registry` did `float(None)` on an explicit
  null in the registry; a null now falls back to the default (a missing value is
  not a zero threshold).
- **Correctness (authorship):** retraction records were treated as authored works
  by recognition and novelty - a withdrawal's reason text could be "recognised"
  or counted as prior art. `RETRACTION_KIND` is now a ledger constant and both
  layers skip it.
- **False green (pipeline):** with no history and no registry, the headline still
  read "full audit coverage, no lapsed reviews" - a clean bill for checks that
  never ran. The headline now distinguishes *not checked* from *checked and
  clean*; `reviews_checked` makes the registry-unavailable case explicit. This is
  the project's own thesis turned on its own output.

Also expanded: the published manifest now states **standing** (what is retracted
or tainted), so a defensive-publication record never silently shows withdrawn
work as current.

## Step 12 — One-call audit: don't let a check be forgotten

The system had grown several independent guarantees - chain intact, signatures
valid, nothing trustworthy retracted, manifest matches the ledger - each its own
command. A guarantee you have to remember to run is a guarantee you will
eventually skip, and a skipped check is its own false green. `audit_ledger`
(CLI: `audit`) composes them into one report and one exit status.

It also adds a guarantee the parts could not give: **manifest freshness**. If the
ledger grew since `MANIFEST.md` was written, the published record no longer
matches the private one - their head hashes differ - and the audit says so. A
defensive-publication record cannot quietly fall behind what it attests. A
retraction on file is reported as *standing*, not as a failure: withdrawing your
own work is legitimate; only a broken chain, a bad signature, or a stale manifest
fail the audit.

## Step 13 — Verifiable anchors: the timestamp made checkable

`external_anchor` was a string nothing checked. `anchors.py` verifies it. The one
witness available in any checkout is a **git commit**: a record that references
commit C was created no earlier than C, so C's commit date is a provable
lower-bound on the record's age - and once the ledger is pushed, the commit that
*contains* a record bounds it from above (it existed by then). Both dates are
GitHub's, not the author's, which is what makes the priority claim real to a third
party. `python -m authorship anchor` resolves every record's anchor and prints the
witnessed date.

OpenTimestamps would be the stronger anchor (Bitcoin-attested, no trusted
server), but its calendars were unreachable from the build environment - so
rather than ship untested network crypto, the interface is left pluggable on the
anchor scheme (`git:` / `ots:` / `tsa:` / URL) and any scheme without a reachable
witness is reported **unverified**, never faked. An honest "not checked" beats a
false green: the system's first rule, applied to its own proof of time. The git
ref is validated as a hex sha before it is ever handed to git, so a crafted anchor
cannot smuggle in a flag.

## Step 14 — The repo gates its own integrity

The first pipeline applied the L1 idea to itself: the test suite is a pass/fail
gate on every commit. This closes the loop for the authorship half too. CI now
runs an `integrity` job - `python -m authorship audit` (chain + signatures +
standing + manifest freshness) and `python -m authorship anchor` (every external
anchor resolves to its witness) - so the repository cannot merge a state where
the ledger has drifted from its manifest, a record has been tampered with, or an
anchor points nowhere. The job checks out full history (`fetch-depth: 0`) so the
`git:` anchors can be resolved against the commits they name. The system now
guards its own integrity the same way it asks you to guard yours.

## Step 15 — Open, drop-in, self-protecting: the system as a backing for anyone

The framework stops being *one person's* ledger and becomes an **open backing**
anything can align to. Three moves:

- **Portable identity.** `config.py` holds author/defaults in a small JSON, so the
  same code author-stamps any environment for whoever runs it - nothing is wired
  to one owner.
- **Drop-in auto-stamp.** `init` scans a repo, imprints every tracked file with a
  git anchor, publishes the manifest, and (with `--hook`) installs a pre-commit
  auto-bookkeeper. `bookkeep` re-imprints only what changed. Drop the framework in,
  and the environment becomes a tamper-evident, attributable record in one command.
- **It protects itself.** `selfcheck` fingerprints the framework's own source and
  verifies the running code against `self_manifest.json` - the auditor auditing
  itself. Tamper-evident, not tamper-proof; the regress is acknowledged and bottoms
  out, as always, in a human reading a diff in the open.

And the capstone - the equation the whole project has been circling:

> **signal(purpose) = alignment(integrity) × direction(truth)**

`signal.py` computes it. A *product*: alignment(integrity) is "is the thing (and
the auditor) sound?"; direction(truth) is "does it point at real, attributed
sources?". Either factor at zero zeros the signal - a failsafe is trustworthy or
it is not. When both hold, the system is exactly what it set out to be: a backing
that distinguishes and protects truth. CI now runs `selfcheck`, `audit`, `anchor`
and `signal` on every push, so the repository proves its own signal == 1.

## Step 16 — Alignment of information: purpose x truth

`signal` measures the *system* (is the backing sound and pointed at truth?). This
step adds the measure one level down - the place of a single *piece of
information* in the stream of known knowledge:

> **alignment = purpose x truth**

- **purpose** - contribution to the stream: how much it adds that is not already
  on record (novelty, `1 - similarity`). A duplicate adds nothing; new material
  adds a lot.
- **truth** - coherence with the whole recorded corpus: the corpus is sound (the
  chain verifies), distinct sources corroborate it, and it does not cohere with
  retracted or tainted material. Stated plainly as a **proxy for corpus-coherence,
  not an oracle of absolute truth** - the cardinal limit the P-docs named: data
  cannot reveal its own legitimacy.

It is **descriptive, never a gate** (L2-Observation-shaped). The product makes the
quadrants honest: brand-new work scores high purpose x low truth - *purposeful but
not yet aligned*, because corroboration has not accrued. That is a description of
its place in the body of knowledge, not a verdict on its worth, and nothing about
a low alignment withdraws the protection the rest of the system gives it. As a
work is corroborated, cited, and derived upon, its truth-fit - and so its
alignment - rises. The two products live at two levels and do not collapse into
one: `signal` guards the backing; `alignment` situates the knowledge.

## Step 17 — Truth as completeness, and the auditor's neutrality

The deepest correction to the model: truth is **not 1 (absolute)**. It is the
*proportion of the puzzle definitively assembled* - how many aligned, definitive
pieces the author and its mirror have fitted together, of the elements the whole
logical truth needs. The per-piece question stops being "is this true?" and
becomes **"does this get me closer to 1?"** (`truth --marginal <id>`).

`truth.py` measures completeness against an **authored frame** (`truth_frame.json`)
- the map of which records resolve which elements, the thread of conclusions
(`requires`), and known contradictions. The system does not invent pieces; it
measures the ones humans and their mirror assemble, and enforces that each one
*aligns*: a piece counts only if **held** (sound, attributed, not
retracted/tainted), an element resolves only if its premises (`requires`) resolve
- a conclusion needs its thread - and a contradiction between two held pieces
**contests** their element until a human resolves the fork. The denominator is the
*currently-known* frame, which can grow as we learn we need more pieces, so
completeness is "of the known frame" and 1.0 is approached, never asserted. (The
shipped frame deliberately leaves `absolute-external-time` open - the real OTS gap
- so the repo's own truth reads 0.80, not 1.)

And the auditor's stance, stated once and load-bearing: it **protects the
integrity of current and future truth, but neither impedes nor accelerates** the
human work of reaching it. Every measure (`align`, `truth`) is descriptive, never
a gate; the system records and protects pieces but never fabricates them and never
blocks one from being added. It guards the path and the pieces - it does not walk
the path. That is what keeps an integrity auditor from becoming a gatekeeper of
truth, which is the one thing it must never be.

## Step 18 — Alignment accrues over time

Alignment was a snapshot; knowledge is not. A piece earns its place as the stream
builds on it, so `alignment_of(record_id)` reads a recorded piece against the
*current* corpus and lets its truth climb:

- **purpose** is fixed - novelty *at creation*, measured only against the pieces
  that preceded it in the chain (recoverable from the append-only order), so a
  foundational early piece keeps its high purpose.
- **truth accrues** - distinct *other* authors who corroborate it, by
  independently restating it or by deriving from it, raise its corroboration;
  **influence** (transitive descendants) grows alongside. Corroboration must be
  *independent*: your own derivations grow influence but not truth. A retraction
  collapses accrued truth - a contested thread holds none.

`accrual.py` makes the climb auditable: `snapshot` appends a timestamped reading
to an append-only log, `history`/`trend` show the rise. It is still descriptive,
never a gate - it records how the corpus has *come to rest* around a piece over
time, exactly the way real corroboration works: not asserted at birth, earned as
others build on it. This is the temporal face of `alignment = purpose x truth`,
and it is what lets the system reflect knowledge maturing without ever pushing it.

## Step 19 — The accrual log fills itself

Accrual was real but manual - you had to run `accrue`. A record of how knowledge
settles should not depend on remembering to take readings. `Imprinter(ledger,
accrual_log=...)` (CLI `--accrue`) now auto-snapshots, on every imprint, the
alignment of **every piece the imprint affected**: the new piece's baseline, each
parent that just gained a descendant, and every existing piece this one
corroborates (independent overlap). A retraction snapshots the targets whose truth
just collapsed.

So the climb records itself as the corpus grows: imprint a foundational piece, and
later imprints by others write its rising readings into the log without a manual
step - the temporal truth of `alignment = purpose x truth` captured automatically,
still descriptive and still neutral (it observes the accrual, it does not cause
it).

## Step 20 — Accrued standing in the published record

The manifest is the artifact used as evidence, so it should show not just that a
piece exists but how it has *settled* in the corpus. Each row now carries an
`align` column - `value/influence`, where `value = purpose x truth` and
`influence` is the count of downstream pieces that build on it. Because alignment
accrues, the published record reflects how the field has come to rest around each
piece, and re-publishing later shows it climb.

It stays honest in the same two ways everything here does: the value is labelled
corpus-coherence (a proxy, not absolute truth), and it is **shown, never
enforced** - the manifest reports standing, it does not rank or gate work. A
self-authored piece with downstream-but-same-author derivations shows influence
without truth (e.g. `0.00/2`), exactly as it should: building on your own work is
influence, not independent corroboration.

## Step 21 — Truth reframed: coherence of the picture, not a count of gaps

A correction that changes the measure. Truth is **not** "how many elements we
still need" (a checklist of gaps), and not "truth = 1". It is the **coherence of
the framework within the universal totality of the correct puzzle of information
threads**: of the elements we have *placed*, how much of the picture holds
together as one grounded, contradiction-free web. The question becomes "how much
of the truth *is* this picture currently?"

So the denominator changed - from "the declared frame (held / total)" to "the
assembled picture (the elements a held piece actually stands behind)". An element
with no piece behind it is simply **not part of the picture**, never a gap counted
against it. `truth.py` now reports:

- **picture** - how many coherent elements the picture currently *is* (held,
  grounded, uncontested);
- **coherence** - of the placed elements, the fraction that hold together (a
  dangling conclusion or a contradiction does not cohere);
- **connectedness** - whether the coherent threads form one puzzle or several
  fragments (the universal totality is one fully-connected web).

`coherence = 1.00` is honest precisely because it is *of the current picture* - it
says the threads you have hang together, not that you hold the whole truth. The
whole is the universal totality, approached by weaving in more correct threads,
never asserted reached. Marginal becomes structural: a piece's contribution is how
many coherent elements rest on it (remove `information-framework` and all four
elements dangle - it carries 4). Still descriptive, still neutral.

## Step 22 — Coherence that emerges from the record itself

The frame in Step 17/21 is *authored* - a human draws the map of which pieces
resolve which elements. `coherence.py` complements it by measuring coherence
straight from the ledger, with **no frame to declare**: the threads emerge from the
record itself - **lineage** (a derivation links to each parent it builds on) and
**corroboration** (two pieces by *distinct* authors that overlap). Over that
emergent graph of held pieces, corpus coherence is how much of the whole forms one
connected web versus scattered islands - the universal-totality ideal being one
fully-connected puzzle.

It is honest in the way only an emergent measure can be: it reports what the record
*actually* connects, not what we wish it did. On this very repo it reads 0.75 - the
README is an island, because it carries no lineage or independent corroboration to
the other pieces. That is not a flaw to paper over; it is the measure telling the
truth about the structure of the record. An island is not wrong, only not yet woven
in. Two coherence views now stand side by side: `truth` (against an authored frame)
and `coherence` (emergent from the corpus), and they are honest precisely where
they disagree.

## Step 23 — Structural health in the evidence record

The manifest already showed each piece's accrued standing (`align`); it now also
shows the *whole web's* health in its header: corpus coherence, how many pieces sit
in one web, the component count, and any islands. So the published evidence record
answers, at a glance, not just "is each piece sound and attributed?" but "does the
body of work hang together as one puzzle, and what is not yet woven in?" - shown,
never enforced, like every other standing the manifest reports.

## Step 24 — Declared contradictions: the fork made first-class

Coherence required "each piece must align" and the frame could list contradictions,
but the corpus had no way to *say* "these two conflict". A contradiction is now an
attested ledger record (`kind="contradiction"`), the corpus-level sibling of a
retraction: where a retraction withdraws one piece, a contradiction **contests
two**. It is declared, never auto-detected - the same attestation-not-forensics
honesty as `source`: no system reads two texts and proves they conflict, but who
disputed what, and when, is chained and provable.

While a contradiction stands, both pieces are **not definitively held** - they drop
out of the held set, so they leave the coherent picture (`truth`), leave the corpus
web (`coherence`), and their alignment truth collapses. This propagates through one
place - `held_record_ids` now excludes `disputed_ids` alongside retraction taint -
so every coherence view honours the fork uniformly. A fork is resolved the way it
was made: a human retracts one side (or retracts the contradiction itself), and the
pieces return to the picture. The auditor records the disagreement and withholds
"definitively held" from a contested claim; it does not decide who is right - that
is the human's call, exactly as neutrality requires.

## Step 25 — One screen: the whole standing at a glance

The system grew many honest measures - signal, self-check, chain, retraction
standing, disputes, corpus coherence, frame truth. Each answers one question; read
apart, the whole picture is easy to lose. `status` composes them into a single
screen and one exit code (driven by `signal`), so a person - or a CI step - can see
at once whether the backing is sound, what it holds, what is contested, and how
much hangs together:

```
== authorship status ==
  signal:     ... = 1  ->  trustworthy backing for truth
  selfcheck:  OK
  chain:      OK  (0/4 signed)
  standing:   all records active - no retractions on file
  coherence:  0.75 (3/4 in one web; 2 component(s)); islands ['information-readme']
  truth:      picture 4, coherence 1.00, connected 1.00
  records:    4
```

It composes only already-tested functions and gates on nothing new - a reader, not
a ruler. The manifest's standing line now also names any disputed (forked) pieces,
so the published evidence record shows active contradictions, not just retractions.
A dashboard is the right last touch: the system has many true things to say about
itself, and this is where it says them together.

## Step 26 — Information type, and the transcription journey

Two new axes, distinct from anything before. First, **information type** (the
*medium*: code / image / message / data / text / binary), orthogonal to `kind`
(the *role*). It is detected from magic bytes, then extension, then a UTF-8 sniff -
and semantic types like "message" are declared, not guessed (attestation, not
forensics). The ledger now fingerprints **bytes**, so a photo is documented by its
content hash with an empty recognition signature: tamper-checkable, never falsely
"matched". Every imprint and every stamped file now carries its type.

Second, the **transcription journey**. An input is not its final form; it enters,
is read, becomes output, becomes code. `transcribe(element, stage, ...)` snapshots
the element at each stage - tagged with its type, chained to the stage before it -
so the path `entry(image) -> read(text) -> code(code)` is a legible, tamper-evident
chain of custody. `journey` reads it back. The manifest header now tallies the
information types the record spans.

This is the system widening from "documents and frameworks" to *any* input,
documented as the type it is at each step of being transcribed through the system -
without loosening a single integrity guarantee: every stage is a normal chained,
attributable, anchorable record.

## Step 27 — Checking the journey against the pipeline

A journey has an expected shape - `entry -> input -> read -> output -> code` -
so the system should be able to say whether a given element followed it.
`check_journey` compares the actual stage sequence to the pipeline and reports
three things: **out-of-order** steps (a stage that went backwards), **skipped**
stages (expected stages passed over between the first and last reached), and
**off-pipeline** stages (labels not in the pipeline at all).

It is descriptive, never a gate - the cardinal rule again. A skipped or
off-pipeline stage may be entirely legitimate (not every input is read before it
becomes code); the check reports the shape so a human can judge it, and `journey`
prints the finding only when there is something to note. This closes the
transcription feature: an element's path is not just recorded, it can be read
against the pipeline it was meant to follow - without the system ever forcing that
path.

## Step 28 — Journeys in the dashboard; a project-declared pipeline

Two finishing touches that wire transcription into the rest of the system. The
pipeline is no longer fixed: a project declares its own stage order in
`.authorship.json` (`pipeline`), and `check_journey` / `journey` honour it - so the
"correct order" is the author's to define, not the framework's to impose (the same
neutrality, now extended to the lifecycle shape itself). The default remains
`entry -> input -> read -> output -> code`.

And `status` now reports transcription at a glance: how many elements have
journeys, and which ones carry pipeline notes (skipped / out-of-order /
off-pipeline). So the one-screen view covers the whole system - soundness,
standing, disputes, coherence, truth, and now the lifecycles of the inputs moving
through it - each shown, none enforced.

## Step 29 — Portable certificates: evidence for one piece, on its own

Everything so far proves things *with the ledger in hand*. But evidence often
travels alone - you want to hand someone proof of one artifact without the whole
record. `cert` exports a single record as a self-contained certificate; anyone with
just that file (and, optionally, the content) can `verify-cert` it without the
ledger:

- **internal integrity** - the recorded `entry_hash` still matches the record's
  contents (a tampered field is caught);
- **identity** - if signed, the signature verifies under the stated public key,
  and you can pin it to a key you trust to defeat a forger re-signing under their own;
- **the content** - supply the bytes and they must hash to the certificate's hash.

An unsigned certificate proves integrity only; the signature proves identity -
the same line the whole system draws. This is the final shape of "a backing anyone
can use as evidence": the proof for a piece is portable, checkable by a stranger,
and reveals tampering or a wrong key on its own.

## Step 30 — Two parallel streams: human input vs. the mirror's expansion

The `source` axis already says who produced each piece; read across the whole
record it forms two streams running in parallel - what the human put in, and what
the mirror expanded. `streams.py` makes them legible and gauges their
**parallelism**: of the model-involved stream (mirror + collaboration), how much is
**grounded** in the human stream (has a human ancestor via lineage) versus
**untethered** (mirror thought with no human origin). High parallelism means the
mirror is reflecting the author - the two streams running together; low means the
mirror has drifted off on its own. It is the "distinguish a mirror from its author"
thesis turned into a measure over the whole corpus, surfaced in `status` and the
manifest. Descriptive, never a gate.

## Step 31 — Gauging an input: purpose, coherence, and the noise threshold

For incoming information, three honest questions answered together (`gauge`): is it
**new**, what is its **purpose** (contribution), and does it **cohere** (is it
corroborated). From those, a defining line for truth:

    NOISE  = neither new nor independently corroborated.
    SIGNAL = it advances the record (purpose) OR is backed by >= 2 distinct sources.

So a genuinely new contribution is signal; a multiply-corroborated restatement is
signal (it reinforces); but a redundant restatement that adds nothing and that no
independent source backs is noise for truth. The **noise threshold** is an authored,
calibrated proxy - the livable line, like every threshold here. "Purpose" is the
information's *functional* contribution, measured; not the author's inner intent,
which no system can read. The gauge classifies; it never blocks - a human still
decides what to do with the noise.

## Step 32 — Locating an input within the two streams

The streams view and the intent gauge meet here: `locate_in_streams` runs the
novelty/corroboration measure *against each stream separately*, so a contribution
is placed - is it new to the **human** stream, the **mirror** stream, or both?
Four placements, each meaningful: new to both (a genuinely fresh contribution);
already in the human stream, new to the mirror (the human led); already in the
mirror stream, new to the human - *"the mirror reached it first"* (model-originated
content a human is now restating); or present in both. `gauge` prints this
placement under its signal/noise verdict.

This is the sharpest form of "distinguish input from the mirror's expansion": not
just *whose* a recorded piece is, but, for incoming information, which of the two
parallel streams it already belongs to - so a human can see when they are adding
to their own thought versus echoing the mirror's. Descriptive, never a gate.

## Step 33 — Following the thread of conclusions

The record had every relationship but no way to *walk* one. `lineage_trace` (CLI
`trace`) follows a record's whole thread: its **ancestors** (the prior pieces it
transitively rests on - the conclusions it was built from) and its **descendants**
(everything that transitively builds on it). For any piece you can now see the
chain it stands on and the chain that stands on it - the "correct thread of
conclusions" made navigable, the same lineage that licensing, derivation,
coherence and the streams all already ride. An origin rests on nothing; a leaf is
built on by nothing; everything between names both sides. Read-only, descriptive -
it traces the thread, it does not judge it.

## Step 34 — A second review pass: edges hardened

Running the whole system end to end surfaced ergonomic and consistency gaps (not
core-logic failures), each fixed with a regression test:

- **Clean CLI errors.** Missing record (`trace`/`accrue`/`cert`), a missing file,
  and malformed certificate JSON raised raw tracebacks. `main` now catches the
  user-facing exceptions (ValueError - which covers JSON/Unicode decode errors -
  KeyError, OSError) and prints `error: ...` with exit 1.
- **Binary `imprint`.** `imprint` read files as text and crashed on a photo. It
  now reads bytes, hashes binary content for integrity, and records the detected
  type - so any input can be imprinted, not only text.
- **Latest-version lookups.** Re-imprinting an id appends a new version (which
  `bookkeep` does for edited files), but `cert` and `alignment_of` returned the
  *first* version while `trace` used the *latest* - inconsistent. All id lookups
  now return the latest (current) version.
- **Distinct disputes.** `dispute a a` is refused: a contradiction needs two
  distinct records.

The suite grew 187 -> 198. The lesson is the project's own: a system that vouches
for integrity has to be poked at its edges, and report cleanly when it cannot do
what it was asked - never crash, never a false green.

## Step 35 — Query and federation: navigating one record, and meeting another's

Two capabilities for scale and for the open, multi-party world the framework was
always meant for.

**Query** (`find`): a growing record needs navigation. `query_records` filters by
any combination of fields - author, source, kind, information type, element,
license, signed-or-not - returning the matches. Read-only; it surfaces, it does
not change.

**Federation** (`federate`): the framework is a backing many people can keep, so
two records must be able to meet. Given your ledger and another's, it finds the
artifacts you **share** (same content), what is **unique** to each, and the
load-bearing case - **contested** artifacts: the same content claimed by *different
authors*, where priority decides "this was mine first". Priority is by each
ledger's own `recorded_at`, a self-reported clock, so it is reported as a
heuristic, not a verdict: a hard cross-party priority needs a shared external
witness (both anchored to one public timeline). Federation surfaces the conflict
and the claimed times; a human, or that anchor, settles it - the auditor stating
exactly how far its evidence reaches and no further.

## Step 36 — The OpenTimestamps hook: wired, dormant until the net is open

Every external-time claim so far bottoms out in a witness *some party controls* - a
git commit (the host's clock), a `recorded_at` (the author's). The one witness no
party controls is a public blockchain, and OpenTimestamps anchors a hash to Bitcoin
time for free. `otstamp.py` wires that in: `stamp_digest` / `stamp_head` submit the
chain head's sha256 to the public OTS calendars over their HTTP API and store the
pending proof; `anchors.verify_anchor` recognises an `ots:` anchor; the `ots-stamp`
CLI drives it.

It is deliberately **dormant until activated in an open environment**. The build
sandbox cannot reach the calendars (403/blocked), so - true to the cardinal rule -
the hook reports "dormant - activate in an environment with network access" and
returns no proof rather than fabricating one. It never crashes offline; it records
which calendars it could not reach. Full Bitcoin-attestation verification is
delegated to the `opentimestamps` client (`pip install opentimestamps`,
`ots upgrade` / `ots verify`), which the `ots:` anchor names instead of guessing.

This closes the loop the git anchor and federation both left open: drop the
framework into an environment with network, run `ots-stamp`, and "this was mine
first" - even across strangers - rests on a clock none of them owns.

## Step 37 — An algebra of concept units (composition over a prerequisite order)

The framework already had one *algebra* hiding in it: the license lattice, which
composes parents' rights by taking a bound in a restrictiveness order. This step
asks what else is shaped like that - and knowledge is. A concept does not stand
free; it rests on the concepts it presupposes. Declare those prerequisite edges
and concept units become a lattice you can compute with.

The construction mirrors `licenses.py` deliberately. Identify a concept with its
**prerequisite closure** (itself + everything it transitively requires); then the
operations are exactly set union and intersection on those closed sets:
**combine** (join - the union of what two concepts rest on), **common** (meet -
their shared foundation), **precedes** (the order - closure containment). Closed
sets are closed under both union and intersection, so it is a genuine bounded
distributive lattice; `Concept` exposes `|`, `&`, `<=` so it reads like the
algebra it is, and the laws (commutativity, associativity, idempotence,
absorption, the order↔ops bridge) are tested, not assumed.

Two choices keep it honest, both inherited from the spine. First, the operations
are exact proofs *about the structure*, but the structure is an **authored map** -
`concept_units.json`, seeded with elementary algebra - so it carries its
provenance and is a proxy for the subject, not the subject itself. Second, a
malformed order is **surfaced, never resolved**: a prerequisite cycle or a
dangling edge leaves the order undefined, so `validate_units` reports it and
`ConceptAlgebra` refuses to build - the same move as two conflicting copyleft
terms surfacing rather than being silently picked. The derived learning order is
descriptive, never a gate: it guards the structure, it does not walk the path for
you.

## Step 38 — Integrity question gates (a verdict per question)

`signal` had collapsed the whole system to one bit and `audit` to three lines;
neither showed *which* integrity question was failing, or what a green answer
actually bought. This step poses the load-bearing questions one at a time — each a
named gate with its own verdict and, the spine made literal, what a pass **proves**
and the **gap** it leaves.

The split follows the framework's own fault line. **Blocking** gates ask whether the
backing is sound (chain, signatures, the auditor's own code, anchors, attribution,
manifest freshness) — exactly what `signal` and `audit` already enforce, decomposed
so each is answerable on its own; a failed blocking gate fails CI, because a
failsafe is trustworthy or it is not. **Advisory** gates ask standing questions
whose honest answer may legitimately be "no" (a retraction, an open dispute, an
ungrounded reflection); those surface the gap and never block — the neutrality rule
the descriptive measures run on.

## Step 39 — Sorting the integrity questions themselves: signal from noise

Before a question can become a gate, the *question itself* must read as signal. So a
set of candidate integrity questions was sorted the way `gauge` sorts an input — and
*out of bounds* counts as noise too. The in-bounds ones each ground to a capability
already present (what is it → observe + type; is it new → novelty; good/bad → gauge,
read functionally; where on the timeline → the concept algebra; known/unknown →
novelty + the held set; how connected → coherence + accrual).

The out-of-bounds ones are **refused**, each naming the commitment answering it would
break: the system does not read inner intent or instinct (purpose is measured, never
intent — which no system can read), does not rank the worth of a person, does not
ration access by merit, and does not model a person to steer them (a mirror reflects
the author's information; it does not model the human). The refusals are recorded
*with their reasons*, so the boundary is itself auditable.

## Step 40 — Placing the idea on the depth scale

One sorted-out question had a sound kernel: placing *a person* on a depth scale is
out of bounds, but placing *an idea* is not — that is exactly what the prerequisite
lattice already knows. So `depth` was added to the concept algebra: a unit's rank on
the scale, the longest chain of prerequisites beneath it (roots at 0), distinct from
its order in the learning sequence and from the size of its closure. `ranked` lays
out the whole scale; `concept depth` reads it. An exact proof about the structure,
over an authored map — and it places the idea, never the person.

## Step 41 — Independence-aware corroboration (two mirrors are not two sources)

A Goodhart hole sat at the centre of the truth metric: `truth` rose with distinct
author *names*, so in a corpus that is increasingly model-produced, two outputs of
one mirror — or a mirror echoing the very piece it reflects — counted as independent
corroboration. Synthetic consensus could solidify truth.

Truth now accrues only on independent **voices**, read on the provenance axis:
humans (by author) and human-directed collaborations (keyed by their drafting model,
so the same model collapses to one) **solidify** truth; a pure mirror reflecting a
piece only **expresses that truth exists** — it lifts truth to a floor (the 0.2
signal line) and adds influence, but never solidifies, and no amount of mirror
agreement reaches 1. A contradiction still collapses truth to 0. Independence is an
attestation (same actor, declared lineage), not a forensic finding — the same
humility the whole system runs on.

## Step 42 — The frontier: the open edge of the picture and the lattice

The truth model deliberately drops an element with no held piece behind it ("not a
gap counted against it"). `frontier` names what it drops, without changing the
measure: the open questions the coherent web reaches toward. It reads two authored
maps — the truth frame (unplaced elements split into those whose ground already
coheres and those still resting on un-cohered ground, each by depth along the thread
of conclusions) and the concept lattice (its furthest tips, by depth). Exposed as a
standalone `frontier` and a `truth --frontier` flag. Descriptive, never a gate, and
honest that it is only as complete as the authored maps.

## Step 43 — The framework records its own evolution (and measures it)

This journal entry is itself the ritual. Steps 38–42 are appended and the file
re-imprinted (`kind: reasoning`, owned by the author, drafted by the mirror), so the
reasoning behind the new capabilities is chained and timestamped alongside the code.
And the truth frame is extended — `checks-become-gates`, `questions-sorted-signal-noise`,
`idea-depth-scale`, `corroboration-stays-independent`, `the-open-edge`, each resolved
by this journal — so the new work does not merely sit in the code but enters the
**measured picture**: the assembled web grows, and `truth` / `frontier` now report
the framework's own latest standing. The system documents its own growth under its
own rules; the map stays authored, never fabricated.

## Step 44 (sketch — on the frontier, not yet built) — The signal identifier and the dual-stream identity

Unlike Steps 0–43, this is **design recorded ahead of build** — the repo's own
`frontier` turned on its own roadmap. It is not yet implemented or imprinted; when
it is built it becomes a normal imprinted step. The full reasoning is in
[`identity-flow.md`](identity-flow.md); the kernel:

The framework proves authorship two ways — the `author` *attestation* ("this is
mine") and an Ed25519 *signature* (proof, but only where the private key lives).
That leaves identity **one-sided** (the human asserts; nothing on the system's
side independently agrees), **custody-bound** (provable only on the computer that
holds the key, so web-session work shows Unverified), and bound to **works, not a
person**. The sketch closes all three:

- **A minted system-id beside the human name** — the "student number" to the
  `author` "name": a `kind:"identity"` claim binding id → names/emails → keys
  (root + delegated) → account handles, owned and revocable by the person.
- **Mutual identity as a product** — `identity = assertion(person) ×
  corroboration(system)`, the same shape as `signal`. The person signs the claim;
  the system *independently* corroborates from recognition (`recognise.py` turned
  on the person), stream parallelism (`streams.py`), and the account channel.
  Recognition stays a **proxy, never proof** — the discipline inherited verbatim.
- **The dual stream — cloud and computer** — custody (the local key: proof,
  absent in web) and account (the platform's session attestation: a witness whose
  binding you do not control, exactly like a `git:` anchor's clock). Verification
  becomes a tier — KEY-VERIFIED / ACCOUNT-ATTESTED / UNATTESTED — and a
  **delegated session key** (cloud key ≠ root key, pinned to the id by a recorded
  delegation chain) makes web-built commits Verifiable without the root key ever
  leaving the computer.

The load-bearing constraint, carried from Step 39's refusals: it **places the
work, never judges the person** — consented, self-owned, descriptive, never a
gate. Recognising your work must never slide into modelling you.

## Step 45 — The dual stream, made operational and recorded (first slice built)

Step 44's sketch became code. The occasion was concrete: commits built in a web
session showed **Unverified**, because signing needs the private key and the key
(correctly) lives only on the author's computer. The cloud cannot hold the root
key — so, exactly as the sketch said, it gets its **own** key.

What shipped:

- **`identity.py`** — binds a person to their keys across two streams. The
  binding (`id → names / emails / accounts / keys`) lives in a published file
  (`authorship_identity.json`) and is **attested in the ledger** as a
  `kind="identity"` record (added to `NON_WORK_KINDS`): the chain holds the
  binding's fingerprint, so it is tamper-evident the same way an imprinted
  document is. `verify_identity` catches any drift between the file and its
  attestation and reports whether a **root signature** has ratified it.
- **Two streams, honest tiers.** Each key carries its `stream` (computer / cloud)
  and `role` (root / delegated). `classify_key` places the signer in one of four
  tiers, kept in **distinct words** so the weaker never wears the stronger's
  clothes: `KEY-VERIFIED` (root key — custody proof) › `DELEGATED` (root-ratified
  cloud key — proof as far as the delegation holds) › `PROPOSED` (a cloud key on
  file, not yet ratified — account-attested at most) › `UNATTESTED`.
- **The cloud key, operational.** SSH commit-signing was unavailable in the build
  environment (`ssh-keygen` absent), so the delegated cloud key is a **GPG** key
  generated in the session; the author keeps their SSH key as the *computer*
  stream. Both register on the account; both verify. The author's identity is
  recorded with the SSH root key as `KEY-VERIFIED` and the GPG cloud key as
  `PROPOSED` until it is registered and root-ratified.
- **`whoami`** reads it back — the dual stream, its verification, and each key's
  tier, at a glance.

The discipline held end to end: the cloud key is recorded as **proposed, not
authorised** — the session cannot vote itself authority the root never gave (the
anti-forgery rule from Step 7). Ratification is the human's act, with the root
key, from the local stream. 262 tests; `audit` / `signal` / `anchor` green; the
self-manifest re-baselined for the new module. The person-level recogniser and a
verifiable `session:` anchor remain on the frontier (Step 44), deliberately left
for later rather than half-built.

## Step 46 — Ratification: the root authorises the cloud key (PROPOSED → DELEGATED)

Step 45 left the cloud key honestly **proposed**: on file, but not yet authorised.
This closes that loop with the act the doc reserved for the human — `ratify`. Run
where the root key lives (your computer), it marks the named delegated keys
ratified, rewrites the binding, and records a **root-signed** attestation of it.
Authority is the root's own signature, not a flag the cloud set for itself.

The honesty is structural, not promised. Because the `ratified` flags are part of
the binding the attestation hashes and signs, a flag cannot be flipped without a
new attestation — and `effective_tier` downgrades any "ratified" key to PROPOSED
unless the latest attestation is actually root-signed, so the flag can never
out-run the signature meant to back it (the repo's anti-Goodhart move, applied to
identity). `whoami` now reads through `effective_tier`; a `ratify` CLI verb drives
it and refreshes the manifest. The two-stream picture is now complete end to end:
computer/custody, cloud/proposed, and cloud/ratified, each in its own honest word.
267 tests; the loop from "this is the cloud's key" to "the root says so" is closed.

## Step 47 — Person-level corroboration: the system's own recognition (a proxy)

The cryptographic half of mutual identity (assertion × corroboration) was in place;
this adds the *corroboration* half — the framework's own, independent read on
whether a work belongs to an identity, so identity is not only "the human says so"
but "the system, unprompted, recognises it too." `corroborate_identity` reuses the
exact fingerprint/MinHash recognition the repo already applies to works — and the
*same* authored, calibrated `RECOGNITION_THRESHOLD`, so it adds **no new threshold
liability** — scoped to the works imprinted under the identity's own names.

This is the step that walks closest to Step 39's refused line ("model a person to
steer them"), so the boundary is built in, not promised. It stays an **open,
drop-in framework that only protects authorship, commits and identity**:

- **Proxy, never proof** — resemblance corroborates attribution; only a custody
  signature proves identity. `CORROBORATED` / `WEAK` / `UNCORROBORATED` are kept in
  their own words, never "proven".
- **Places the work, never the person** — it scores a work against a *published*
  corpus the person themselves imprinted (opt-in, self-owned); it does not model,
  rank, profile or steer a human (Steps 39–40).
- **Descriptive, never a gate** — a low signal withholds corroboration; it never
  bars a commit or a person.
- **Portable, wired to no one** — it takes any identity (or the on-disk binding),
  so the backing serves whoever runs it (Step 15). The code is owner-agnostic; only
  the *data* (`authorship_identity.json`) names a person.

Exposed as `corroborate_identity` and a `corroborate` CLI verb. 273 tests.

## Step 48 — The session anchor: the cloud stream's account-attestation as a witness

The last frontier piece from Step 44. A record made in a web session has no local
key, but it runs through an **authenticated channel** - an account, a verified
email, a session. `session:` records that channel as a record's anchor, the
cloud-stream sibling of a `git:` commit: where `git:` witnesses *when*, `session:`
witnesses *through whom*. `sessions.py` builds and verifies a `SessionAttestation`;
`anchors.py` resolves the `session:` scheme; an `attest-session` CLI writes one.

It carries the same honesty the OTS hook (Step 36) and the delegated key (Step 45)
do, and never more:

- **Unsigned -> unverified, not broken.** A bare attestation is a *recorded claim*;
  it resolves as `None` (unverified - trust extends only as far as the platform),
  never `False`, so it never trips `signal`/`audit`, and never fakes a green.
- **Signed -> verified to its issuer, pinnable.** With an issuer signature it
  resolves `True` - but the detail says "proof as far as you trust the issuer, never
  custody". A session witness is corroboration of a channel, never the proof a root
  key gives. Tampering and a wrong pinned key both resolve `False`.

281 tests. This closes the dual stream's *time/witness* axis: a web-built record can
now name both **when** it existed (`git:`) and **through whom** it was produced
(`session:`), each verified exactly as far as its witness reaches - and the
framework stays the open, drop-in backing it has been throughout, protecting
authorship, commits and identity, and nothing more.

## Step 49 — The constellation: many sessions, one unified identifier + cloud key

A person is not one web session but a *constellation* of them - many ephemeral
containers over time. Each gets its own session attestation, but they should roll
up to one identifier. This adds that dimension: the **unified web-session (cloud)
key** is the hub that links an account-holder's accounts to all of their sessions.

- `sessions.py`: a session attestation now carries the `identity` it belongs to and
  the `key_fingerprint` of the unified cloud key it signs under (both folded into the
  signed payload), plus an append-only constellation log (`authorship_sessions.jsonl`).
- `identity.py`: `unified_session_key` names the hub (the delegated cloud key);
  `constellation(identity, sessions)` gathers every session that names the identity,
  an account bound to it, or its unified key, and reports each member's own
  verification - so the many sessions of one person resolve to one identifier.
- `constellation` and an extended `attest-session` CLI.

The custody choice is named, not hidden: one *unified* cloud key shared across the
constellation trades per-session isolation for continuity and register-once-Verified
- and each session stays individually attested (retract one session's records
without touching the key) and the key is revocable in one place. It is still a
**delegate, never the root**, and the rollup is **descriptive, never tracking**: it
gathers sessions the person has themselves attested; it does not locate, profile, or
model anyone. 286 tests. Open, drop-in, neutral - one person, many sessions, one
honest identifier.

## Step 50 — `verify-commit`: the bridge back to the question that started it all

The arc began with "why is my commit unverified?" - and until now the identity model
and git's own signatures sat side by side but never met in code. `verify-commit`
closes that loop. It reads a commit's *actual* signature from git (`%G?` validity,
`%GF` signing-key fingerprint, `%ce` committer email) and composes it with the
binding: git says whether the signature holds and which key made it; the binding says
which stream that key is. A valid signature by a root key is `KEY-VERIFIED`, by a
ratified cloud key `DELEGATED`, by an unratified one `PROPOSED`, by a key not bound
here `UNATTESTED`; a bad/expired/revoked signature is `BROKEN`; no signature is
`UNATTESTED`. On this repo's own HEAD it reads, honestly:
`PROPOSED (git sig 'G') - valid signature; a delegated key ... not yet root-ratified`.

Paired with it, a freshness fix for the one real replay gap: session attestations now
carry an optional `expires_at` (via `ttl_seconds`) and a per-attestation `nonce`, both
folded into the signed payload. An expired attestation verifies as **unverified** (a
stale witness, not a tampering failure), so freshness can never be replayed into a
current proof - the "say exactly how far it reaches" rule, applied to time.

299 tests. The system now *performs* the verification it describes, per commit, and
says - in its own honest tiers - whether a commit is verifiably yours and through
which stream. Still open, drop-in, neutral.

## Step 51 — Interop: the identity as a DID, its attestations as Verifiable Credentials

For the framework to be the open backing it claims to be, a *stranger* must be able to
verify a claim without running this package. So the same facts are re-dressed in the
world's vocabulary for decentralized identity - no new trust, just standard clothing
(`did.py`, the `did` CLI; reasoning in [`interop-flow.md`](interop-flow.md)).

- **`did:key`** - the public identifier, with the Ed25519 key encoded *into* it
  (multicodec `ed25519-pub` + base58btc). Self-certifying: `did_key` mints it,
  `did_key_to_public` recovers the key, so a credential verifies from the DID alone.
  The minted DID comes out `did:key:z6Mk...` - the standard Ed25519 prefix.
- **DID Document** - the binding in standard shape: the Ed25519 key as a full
  `Ed25519VerificationKey2020`, the git keys linked by fingerprint (honestly, since
  the binding stores fingerprints, not full keys).
- **Verifiable Credentials** - any attestation wrapped as a VC and signed; the issuer
  defaults to the signer's own `did:key`, so `verify_credential` needs only the
  credential. The portable certificate (Step 29), in the standard others read.

Two honesty gaps named, not hidden: the proof is Ed25519 over **canonical JSON**, not
strict JSON-LD/URDNA2015 (so it interoperates with verifiers sharing that
canonicalization - stated, not implied); and the **keyless issuer** (Sigstore / OIDC
short-lived certs - the natural cloud-stream issuer that would dissolve the persisted-
key tradeoff) needs network + an IdP, so it is left a **dormant** hook like the OTS
anchor (Step 36), never faked offline.

307 tests. It changes the format, never the trust: a DID is only as good as its key, a
VC only as good as its proof and shared canonicalization, a proxy still a proxy. The
backing now speaks the open standard while staying exactly as honest as before.

## The through-line

> Imprint your information as you make it; record honestly *how* it was produced
> and *what* it reflects; measure what is genuinely new against your own record;
> and publish the tamper-evident result so priority is provable without the
> knowledge being locked away. Protect authorship by disclosure, not secrecy —
> and never let the mirror be mistaken for the source.

---

<!-- Append the next build step above this line, then imprint this file. -->
