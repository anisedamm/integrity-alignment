# Information

A repository about one idea: **a check is a proxy, not a proof — so tell the
truth about the gap.** Two frameworks are built on that spine:

1. A three-layer **data/ML integrity pipeline with an alignment angle**
   (`integrity_pipeline/`) — fast pass/fail gates (L1), describe-don't-judge
   observation (L2), and an anti-Goodhart alignment audit (L3) whose own
   thresholds are registered, whose objective is *computed* not stipulated, whose
   reviews are enforced, and whose sensitive lines carry a two-person rule.
2. An **authorship & integrity framework** (`authorship/`) — an **open, drop-in,
   self-protecting backing** anyone can use as evidence. It imprints information
   into a tamper-evident, timestamped, optionally **signed** ledger; recognises a
   framework as sourced from an individual; distinguishes a **mirror (an AI) from
   its author**; protects expansion (**derivation** + a **license** lattice);
   tracks **revocation**; publishes a defensive-publication **manifest**; verifies
   external-time **anchors**; and computes the system-level **signal = integrity ×
   direction(truth)** and each piece's **alignment = purpose × truth**, which
   **accrues** as the corpus corroborates it. Truth is treated as *completeness*
   (closer to 1, never 1), and the auditor stays **neutral** — protecting truth
   without impeding or accelerating it. See
   [Authorship & integrity](#authorship--ip-framework).

All of `authorship/` is **pure standard library** (the Ed25519 signer is the
vendored RFC 8032 reference), so it adds no dependencies. **277 tests**; CI gates
the repo on its own integrity (`selfcheck · audit · anchor · gates · signal`).

## Data/ML integrity pipeline

The design separates two things that are usually collapsed: a *verdict* (does
this clear the line?) and *understanding* (what is this data, really?) - then
adds a third layer that refuses to trust the verdict on faith.

| Layer | Question it answers | Output | Blocks? |
|-------|--------------------|--------|---------|
| **L1 Integrity** | Does this clear the thresholds I set? | `pass` / `fail` + reasons | yes |
| **L2 Observation** | What *is* this data - shape, drift, where the surprises live? | a description, never a verdict | no |
| **L3 Alignment** | Does "green" still mean we hit the goal? | proxy-to-target gap (anti-Goodhart) | no |

The headline output is deliberately **not** "% green". It is L3's proxy-to-target
gap: the live answer to *"does pass/fail still mean what we think it means?"*

## Layout

```
integrity_pipeline/
  l1_integrity.py    # fast binary gates  (swap-in: pandera / great-expectations)
  l2_observation.py  # describe, don't judge (swap-in: evidently / whylogs)
  l3_alignment.py    # proxy registry audit  (anti-Goodhart, direction-aware)
  objective.py       # compute the realised objective (recall), not stipulate it
  governance.py      # enforce reviews + the multi-collaborator two-person rule
  pipeline.py        # compose L1 -> L2 -> L3
proxy_registry.yaml  # every threshold declared as a proxy, with provenance

authorship/          # pure standard library; no dependencies
  fingerprint.py     # content hashes + MinHash recognition signature
  ledger.py          # append-only, hash-chained, timestamped record
  recognise.py       # attribute an artifact to a registered author
  novelty.py         # is it new? (DUPLICATE / RESTATEMENT / DERIVATION / NOVEL)
  provenance.py      # the source axis: author vs mirror vs collaboration vs external
  imprint.py         # the active recorder: imprint / derive / retract / attribute
  signing.py + _ed25519.py   # Ed25519 identity (vendored RFC 8032)
  licenses.py        # rights lattice, enforced on derivation
  revocation.py      # retraction + transitive resweep (integrity over time)
  manifest.py        # defensive-publication manifest
  anchors.py         # verifiable external time (git today; OTS/TSA pluggable)
  audit.py           # one call: chain + signatures + standing + manifest freshness
  gates.py           # the load-bearing integrity questions, one verdict each (block vs advisory)
  questions.py       # sort the integrity questions themselves: signal (in-bounds) vs noise (out of bounds)
  config.py + init.py        # open, drop-in: author-stamp any environment + bookkeep
  selfcheck.py       # the framework verifies its OWN code (self_manifest.json)
  signal.py          # signal = alignment(integrity) x direction(truth)
  alignment.py + accrual.py  # alignment = purpose x truth, accruing over time
  truth.py           # truth as completeness of an authored frame (closer to 1)
  algebra.py         # an algebra of concept units (prerequisite lattice: combine/common/order)
authorship_ledger.jsonl  MANIFEST.md  .authorship.json  truth_frame.json  concept_units.json
tests/                # 277 tests across both frameworks
```

## Quickstart

```bash
pip install -r requirements.txt
pytest -v
```

```python
from integrity_pipeline import run_pipeline

report = run_pipeline(
    batch=current_df,
    reference=baseline_df,   # enables L2 observation
    history=outcomes_df,     # enables L3 alignment audit
)
print(report.headline)
```

## The three design rules

1. **Never let a verdict masquerade as understanding.** L1 says "passed", not
   "correct". L2 stays separate so there is always a *description* behind the flag.
2. **Every threshold carries its provenance.** `proxy_registry.yaml` records who
   authored each line, the objective it approximates, and the capability it was
   calibrated against. An uncalibrated, unattributed threshold is a liability.
3. **Continuously measure proxy drift from target.** The pipeline's most important
   output is not "green" but *"is green still tracking what we care about?"*

## Why three layers

> The full reasoning chain that produced this design — statuses → proxy →
> integrity threshold → the three layers → the false-green lesson — is captured
> in [`docs/thought-flow.md`](docs/thought-flow.md).


A pass/fail gate (think: a commit status) is an **authored, calibrated proxy** -
a creator's standard of "true", tempered by what the system can actually achieve.
It is blind to anything it was not told to assert, and a green proxy can sit on
top of a missed objective (Goodhart's law). L2 adds the *understanding* a gate
lacks; L3 treats the gates themselves with the suspicion a proxy deserves.

## Orchestration

`run_pipeline` has no orchestrator dependency, so it runs anywhere. The three
calls map one-to-one onto Prefect/Dagster tasks:

```python
@task
def l1(batch):            return gate(batch)          # may raise -> block run
@task
def l2(ref, batch):       return observe(ref, batch)  # never blocks
@task
def l3(history):          return audit_proxies("proxy_registry.yaml", history)
```

### Alignment governance (and why authorship lives here)

L3's discipline now also points at itself. Three gaps the first cut left open are
closed:

- **The audit's own thresholds are registered**, not buried — `audit_config` in
  `proxy_registry.yaml`, read by `AuditConfig.from_registry` (you can't audit the
  auditor, but its knobs no longer hide from the registry).
- **The objective is computed, not stipulated** — `objective.py` measures the
  realised objective (recall) so L3 judges a measured value, direction-aware for
  lower-is-better goals.
- **Reviews are enforced** — `governance.reviews_overdue` turns each `review_due`
  into a gate; a lapsed review fails CI. Sensitive lines carry a
  **two-person rule** (`requires_two_person`), and `governance.under_attributed`
  flags any rule resting on a single signature.

The objective every proxy stands for is **integrity** — informational *and*
intellectual. That is why the authorship framework below is not a bolt-on: it is
L3's objective made first-class, governed under the same registry and cadence
(`authorship_audit_config`). One governance, two halves of one integrity.

## Authorship & IP framework

`authorship/` is an **active recorder** that protects *"this was mine first"*. It
answers four questions about any piece of information and keeps the answers in a
tamper-evident, timestamped, openly-publishable record — refusing to let a weaker
signal borrow a stronger one's authority.

| Question | Module | What it proves |
|----------|--------|----------------|
| Is this mine, and **mine first**? | `ledger.py` + `manifest.py` | a hash-chained timestamp + a published anchor — order is proof; absolute time is proof only as good as its anchor |
| **Where did it come from?** | `imprint.py` (lineage) + `recognise.py` | the closest prior work and the lineage it reflects |
| **Who is the source?** | `provenance.py` | the source axis: **author vs mirror** vs collaboration vs external |
| **Is it new information?** | `novelty.py` | novelty against your own corpus — new *relative to your record* |

### Distinguishing a mirror (an AI) from its author (you)

The load-bearing idea: separate **`author`** (who *owns* it and holds priority)
from **`source`** (how it was *produced*). A model — Claude included — is a
*mirror*: it can produce a sentence without being the source of the idea. So a
mirror-produced record must declare its **lineage** (`parents`) — the
author-information it reflects — and the recorder warns (never blocks) when that
lineage is missing, so a reflection can never be silently promoted to an
origination. `source` is an **attestation**, not a forensic finding: what the
framework guarantees is that the attestation, once made, is timestamped and
immutable.

### Proving a record is *yours* (Ed25519 signatures)

The chain proves a record exists and is untampered; a **signature** proves *who*
wrote it. Each entry can be signed by your private key and verified by anyone
against your **published public key** — so "this is mine" is provable to third
parties, not just asserted.

```bash
python -m authorship keygen                       # one-time: make your identity key
python -m authorship imprint paper.md --author "anise.damm" --title "..." --sign
python -m authorship verify --key .authorship_key # checks the chain AND the signatures
```

The signature signs the `entry_hash` (which already binds all content, provenance
and chain position); your `public_key` is folded into the chained hash, so
identity travels with the record. A forger can re-sign a tampered chain under
*their own* key — so verify against the key you **published**
(`verify(expected_public_key=...)`), which rejects anything "signed by an
unexpected key". The Ed25519 primitive is the vendored RFC 8032 reference
(`authorship/_ed25519.py`), so signing needs **no dependency**. Your private key
is your identity: it is `.gitignore`d and must never be committed.

### The rights axis (license, enforced on derivation)

Authorship answers *whose is it?*; a **license** answers *what may others do with
it?* Every imprint can carry one, and `derive` enforces the one rule that keeps
rights from leaking: **a derivative may not be more permissive than its strictest
parent**. A small restrictiveness lattice (`authorship/licenses.py`) composes
parent licenses — unknown licenses are treated as most-restrictive, share-alike
(copyleft) propagates, and two conflicting copyleft terms surface rather than
being silently resolved.

```bash
python -m authorship imprint paper.md --author "anise.damm" --title "..." --license CC-BY-NC
python -m authorship derive built-on-it.md --author "anise.damm" --title "..." \
    --parents paper            # child inherits CC-BY-NC; it may tighten, never relax
```

### Protect by publishing, not by hiding

Priority is established by **defensive publication** — the open counterpart to a
patent's disclosure. `manifest.py` renders the whole chain into one shareable
document ([`MANIFEST.md`](MANIFEST.md)) whose load-bearing line is the **chain
head hash**: because every entry is chained, that single hash commits to the
entire history. Anchor it to a witness you do not control (commit it to git;
stamp it with OpenTimestamps / an RFC-3161 TSA) and the record becomes provable
to third parties — protecting your information *without locking it away from the
science it should feed*.

```bash
# Press your information into the record:
python -m authorship imprint paper.md --author "anise.damm" --title "My framework"

# Record an AI reflection honestly, with its lineage to your work:
python -m authorship imprint draft.md --author "anise.damm" --title "Expansion" \
    --source mirror --actor claude --parents my-framework

# Ask the four questions about any artifact:
python -m authorship attribute suspect.md

# Publish priority (then commit MANIFEST.md to anchor it):
python -m authorship manifest --out MANIFEST.md
python -m authorship verify
```

The three lower-level signals each capability is built from:

| Signal | Module | What it proves |
|--------|--------|----------------|
| **Integrity** | `fingerprint.py` | a content hash — exact, unforgeable |
| **Recognition** | `recognise.py` | a similarity — a **proxy**, never proof |
| **Authorship** | `ledger.py` | a hash-chained timestamp — order, proof only as good as its anchor |

The recogniser is deliberately a **nearest-neighbour model over MinHash
fingerprints**, not a classifier that announces a winner. It reports three tiers
and keeps "proof" and "proxy" in different words:

- `VERBATIM` — content/normalised hash identical → proof of identity.
- `RECOGNISED` — similarity ≥ threshold → *a proxy for authorship, not proof*.
- `UNRECOGNISED` — nothing clears the (authored, calibrated) line.

```python
from authorship import Ledger, Recogniser

ledger = Ledger("authorship_ledger.jsonl")
ledger.register(                       # documents authorship + a UTC timestamp
    artifact_id="my-framework",
    author="anise.damm",
    title="My framework",
    text=open("framework.md").read(),
    external_anchor="git:<commit-sha>",  # anchor the time to a witness you don't control
)
assert ledger.verify().ok              # tamper-evident: any edit breaks the chain

result = Recogniser(ledger).recognise(open("suspect.md").read())
print(result.verdict)                  # VERBATIM / RECOGNISED (proxy) / UNRECOGNISED
```

### Two parallel streams: human input vs. the mirror's expansion

The `source` axis, read across the whole record, forms two streams running in
parallel — what the **human** put in (`author`) and what the **mirror** expanded
(`mirror`/`collaboration`). `streams` gauges their **parallelism**: how much of the
model-involved stream is **grounded** in the human stream (reflects it via lineage)
vs. **untethered** (mirror thought with no human origin). High parallelism = the
mirror reflecting the author; low = the mirror drifting on its own.

```
$ python -m authorship streams
streams: human x2, mirror x0, collaboration x2, external x0  |  parallelism 1.00
```

### Gauge an input: purpose, coherence, and the noise threshold

`gauge` answers, for incoming information: is it **new**, what is its **purpose**,
does it **cohere** — and draws a defining line for truth:

- **NOISE** = neither new nor independently corroborated.
- **SIGNAL** = it advances the record (new) *or* is backed by ≥ 2 distinct sources.

```
$ python -m authorship gauge new_idea.txt
SIGNAL: purpose 1.00 (novelty: NOVEL), coherence 0.00 from 0 independent source(s) ...
$ python -m authorship gauge a_redundant_copy.txt
NOISE: purpose 0.00 (novelty: DUPLICATE), coherence 0.50 from 1 independent source(s) ...
```

"Purpose" is the information's *functional* contribution, measured — not the
author's inner intent, which no system can read. The gauge classifies; it never
blocks (a human decides what to do with the noise).

`gauge` also **locates the input within the two streams** — is it new to the
*human* stream, the *mirror* stream, or both? The four placements include *"the
mirror reached it first"* (model-originated content a human is now restating), so
you can see when you're adding to your own thought versus echoing the mirror:

```
  placement: already in the human stream; new to the mirror
    vs human:  purpose 0.00, 1 corroborator(s)
    vs mirror: purpose 0.88, 0 corroborator(s)
```

### Information type & the transcription journey

Every input is documented as the **type** it is — the *medium* (code / image /
message / data / text / binary), an axis orthogonal to `kind` (the *role*). Type is
detected from magic bytes → extension → a UTF-8 sniff; semantic types like
"message" are declared. The ledger fingerprints **bytes**, so a photo is recorded
by its content hash (tamper-checkable, never falsely matched).

An input is also snapshotted **as it moves through the system** — `transcribe`
records an element at each stage (`entry → input → read → output → code`), tagged
with its type and chained to the prior stage, so the whole path is a tamper-evident
chain of custody:

```bash
python -m authorship transcribe photo.png --element banner --stage entry --author you
python -m authorship transcribe desc.txt  --element banner --stage read  --author you
python -m authorship transcribe draw.py   --element banner --stage code  --author you
python -m authorship journey banner
# banner: entry(image) -> read(text) -> code(code)
```

`journey` also checks the path against the expected pipeline and notes any
**skipped**, **out-of-order**, or **off-pipeline** stages — descriptively, never
as a gate (a skipped stage may be perfectly legitimate):

```
$ python -m authorship journey doc
doc: entry(text) -> code(text)
  pipeline check: doc [entry -> code]: skipped: ['input', 'read', 'output']
```

The pipeline is **project-declared**: set `pipeline` in `.authorship.json` to your
own stage order (default `entry → input → read → output → code`) and the checks
honour it. `status` reports journeys too — how many elements have one, and which
carry pipeline notes.

### Open & drop-in: stamp any environment in one command

The framework is meant to be an **open backing anyone can use** — not tied to one
owner. Drop it into any repo and it author-stamps the whole environment for
*whoever runs it*, then keeps the books automatically:

```bash
python -m authorship init --author "you" --license MIT --hook  # stamp + install auto-bookkeeper
python -m authorship bookkeep                                   # imprint new/changed files, refresh manifest
python -m authorship selfcheck                                  # the framework verifies its OWN code is untampered
python -m authorship signal                                     # the one verdict (below)
```

`init` writes a portable `.authorship.json` (identity + what to track), imprints
every tracked file with a git anchor, and publishes `MANIFEST.md`. `--hook`
installs a git pre-commit hook so new work is booked before every commit.

### signal = alignment(integrity) × direction(truth)

The system's purpose, computed as one verdict — a **product**, so both must hold:

- **alignment(integrity)** — is the thing sound? The framework's own code matches
  its fingerprint (`selfcheck`), the chain is intact, every signature verifies. A
  tampered auditor vouches for nothing.
- **direction(truth)** — is it pointed at the truth? Every anchor resolves to a
  real witness and every record names its owner and provenance.

```
$ python -m authorship signal
signal = alignment(integrity)=1 x direction(truth)=1 = 1  ->  trustworthy backing for truth
```

If either factor is `0`, `signal = 0` and the verdict says which and why — a
failsafe is trustworthy or it is not; there is no partial credit. The framework
also protects **itself**: `selfcheck` records every package source file's hash in
`authorship/self_manifest.json` and verifies the running code against it, so
tampering with the auditor is tamper-*evident* (committed, git-anchored, CI-gated)
even though — like every claim here — it bottoms out, honestly, in a human reading
a diff.

### The integrity questions, one gate at a time

`signal` collapses the system to one bit and `audit` to three lines — neither
shows *which* integrity question is failing, or what a green answer actually buys
you. **`gates`** poses the load-bearing questions one at a time, each a named gate
with its own verdict and — the spine made literal — what a pass **proves** and the
**gap** it leaves:

```
$ python -m authorship gates
== integrity question gates ==
  ✓ gate     Is the record untampered?  -  chain intact across 5 record(s)
  ✓ gate     Does every signature verify (and, if pinned, under the published key)?  -  0/5 record(s) signed; all present signatures verify
  ✓ gate     Is the auditor's own code untampered?  -  self-check OK: framework code matches its recorded fingerprint
  ✓ gate     Does every external anchor resolve to its witness?  -  5 anchor(s): 0 broken, 0 unverified-here
  ✓ gate     Does every piece of work name its source?  -  5 work record(s); all name a source
  ✓ gate     Does the public record still match the private one?  -  manifest head matches the ledger
  ✓ advisory Is anything retracted or lineage-tainted?  -  all records active - no retractions on file
  ✓ advisory Are there unresolved contradictions?  -  no open disputes
  ✓ advisory Does every reflection (mirror / external) declare its lineage?  -  all reflections declare a lineage
verdict: PASS - 6/6 blocking gate(s) hold
```

The gates split along the framework's own fault line. **Blocking** gates ask
whether the backing is *sound* — chain, signatures, the auditor's own code,
anchors, attribution, manifest freshness — exactly what `signal` and `audit`
already enforce, decomposed so each is answerable on its own; a failed blocking
gate fails CI, because a failsafe is trustworthy or it is not. **Advisory** gates
ask *standing* questions whose honest answer may legitimately be "no" — is
anything retracted, is a contradiction open, does every reflection name its
lineage. A retraction is not a failure; it is the record telling the truth about
itself, so these surface the gap and **never block** (the same neutrality rule the
descriptive measures run on). `gates -v` prints the proof-and-gap behind every
question, and `--pubkey`/`--key` pins identity exactly as `audit` does.

### Which questions even read as signal

A gate blocks only when an answer reads as **noise** — so before a question can
become a gate, the *question itself* must read as **signal**: grounded in the
system's ideas, in-bounds, and answerable without the auditor pretending to see
what no system can see. **`questions`** sorts a set of candidate integrity
questions exactly the way `gauge` sorts an input — signal vs noise — and counts
*out of bounds* as noise too.

```
$ python -m authorship questions
SIGNAL (7) - in bounds, grounded:
  ✓ What is this information?            grounded in: observe + info_type (L2 'describe, don't judge')
  ✓ Is it new?                          grounded in: novelty (DUPLICATE / RESTATEMENT / DERIVATION / NOVEL)
  ✓ Is it good or bad (signal/noise)?   grounded in: gauge - functional, never a moral verdict
  ✓ Where on the knowledge timeline?    grounded in: the concept algebra + the truth frame's thread of conclusions
  ✓ At what depth does an idea rest?    grounded in: the concept algebra's depth (longest prerequisite chain)
  ✓ Is it known or unknown?             grounded in: novelty + the held set + coherence (woven vs island)
  ✓ How connected is this thread?       grounded in: coherence + accrual (on the thread, not the person)
NOISE (7) - out of bounds (answering would break a commitment):
  ✗ ... intent / instinct behind it?    out of bounds: inner intent is unreadable (purpose is measured, never intent)
  ✗ signal-to-noise of the person?      out of bounds: the system gauges information, not the worth of persons
  ✗ ration output / depth by merit?     out of bounds: an open backing - protected by publishing, not by hiding
  ✗ mirror the individual to steer?     out of bounds: a mirror reflects the author's information, it does not model a person
```

The in-bounds questions each ground to a capability the system already has. The
out-of-bounds ones are **refused** — not because they are shallow (some are the
deepest there are) but because answering them would break a commitment the system
exists to keep: it does not read **inner intent or instinct** (*purpose is
functional contribution, measured — never intent, which no system can read*); it
does not **rank the worth of a person** or place *the person* on a depth scale —
though it *does* place **ideas** on one (the concept algebra's `depth`: the longest
chain of prerequisites beneath an idea), because that is information, not a person
(*it gauges information, not persons*); it does not **ration access** by judged
merit (*an open
backing: protected by publishing, not hiding*); and it does not **model a person to
steer them** (*a mirror reflects the author's information via lineage* — its
grounded counterpart is `streams` parallelism, how faithfully output reflects the
author's own stream).

The triad the gatekeeping question reaches for — **preservation (past), protection
(present), propagation (future)** — is real, and the system *does* keep it: the
anchored ledger preserves, the live gates protect, open derivation propagates. It
simply keeps it for everyone alike. The sort is descriptive; it never gates — it
draws the line of what the system will, and will not, claim to know.

### alignment = purpose × truth (per piece of information)

`signal` asks *is the backing itself trustworthy?* (a system-level verdict).
**`align`** asks a different, per-information question — *where does this sit in
the stream of known knowledge?* — and it is **descriptive, never a gate**:

- **purpose** — its contribution to the stream: how much it adds that is not
  already on record (from novelty, `1 − similarity`).
- **truth** — how well it coheres with the whole recorded corpus: the corpus is
  sound (chain verifies), distinct sources corroborate it, and it does not cohere
  with retracted/tainted material. This is **corpus-coherence, a proxy — not an
  oracle of absolute truth** (no system can reveal that).

```
$ python -m authorship align draft.md
alignment = purpose(0.62) x truth(0.50) = 0.31  ->  new but partly corroborated
```

Because it is a product, the quadrants are honest: brand-new work is *purposeful
but not-yet-aligned* (high purpose × low truth) until corroboration accrues — a
description of its place, **not** a judgement of worth, and the system still
protects it in full. A restatement coheres but adds little; a duplicate does
neither. Two levels, both products: `signal = integrity × direction` (is the
backing sound and pointed at truth?) and `alignment = purpose × truth` (what is
this information's place and fit?).

### Alignment accrues over time

A piece earns its alignment as the stream of knowledge builds on it. `alignment_of`
reads a recorded piece against the **current** corpus: its `purpose` is fixed
(novelty at creation, measured only against the pieces that preceded it), but its
`truth` **rises** as distinct *other* independent voices corroborate it — by
independently restating it or by deriving from it — and its `influence` (downstream
pieces) grows. `accrue` records each reading to an append-only log so the climb is itself
auditable:

```
$ python -m authorship accrue f           # right after imprint
snapshot 'f': alignment=0.00 (purpose=1.00 x truth=0.00), influence=0, corroborators=none
# … another author derives from f …
$ python -m authorship accrue f
snapshot 'f': alignment=0.50 (purpose=1.00 x truth=0.50), influence=1, corroborators=['other.person']
$ python -m authorship accrue f --history
'f': alignment rose 0.00 -> 0.50 over 2 reading(s); influence 0 -> 1
```

Corroboration must be **independent** — your own derivations grow a piece's
influence but not its truth. A retraction collapses accrued truth (a contested
thread holds none). Nothing here gates: accrual *describes* how the corpus has
come to rest around a piece, over time.

The log can **fill itself**: imprint or derive with `--accrue` (or
`Imprinter(ledger, accrual_log=...)`) and every imprint auto-snapshots the
alignment of every piece it affected — the new piece, each parent that gained a
descendant, and every piece it corroborates — so the climb is recorded as the
corpus grows, no manual step needed. The published [`MANIFEST.md`](MANIFEST.md)
carries an `align` column (`value/influence`) so the evidence record shows each
piece's accrued standing — shown, never enforced.

### Independent corroboration — why two mirrors aren't two sources

Truth accrues only on **independent voices**, and independence is read on the
provenance axis, not by counting names. Distinct humans each count; a
**collaboration** counts as its human-directed voice but keyed by its *drafting
model*, so two collaborations from the same model collapse to one. And a **pure
mirror** reflecting a piece does not corroborate it — outputs of one model are
correlated, and a model echoing your idea is not evidence for it. A mirror only
**expresses that truth exists** (it lifts `truth` to a floor — the same 0.2 signal
line) and adds influence; it never *solidifies* truth. No amount of mirror agreement
reaches `1.0` — only distinct human / human-directed voices do.

```
$ python -m authorship align draft.md     # corroborated only by two outputs of one mirror
alignment = purpose(1.00) x truth(0.20) = 0.20  ->  new but not yet corroborated
  truth: 0.20  [expressed]  (solidified by: none; truth-exists expressed by mirror: ['claude (mirror)'])
# … then one independent human restates it …
alignment = purpose(1.00) x truth(0.50) = 0.50  ->  adds to, and fits, the body of knowledge
  truth: 0.50  [solidifying]  (solidified by: ['j.rivera']; truth-exists expressed by mirror: ['claude (mirror)'])
```

This closes a Goodhart hole at the centre of the truth metric: in a corpus that is
increasingly model-produced, **synthetic consensus must not read as corroboration**.
The honest limit stays in view — independence is an **attestation** (the same
`source_actor`, a declared lineage), not a forensic finding: the framework discounts
what is *attested* as correlated; it cannot prove two human voices never coordinated.

### Truth as coherence — of the assembled picture, not a checklist of gaps

Truth here is **not `1` (absolute)**, and it is **not "how many pieces we still
need."** It is the **coherence of the framework within the universal totality of
the correct puzzle of information threads**: of the elements we have actually
*placed*, how much of the picture holds together as one grounded,
contradiction-free web. The question is "how much of the truth *is* this picture
currently?" — and the denominator is the assembled picture, never a wishlist.

The logical map — which records resolve which elements, the **thread of
conclusions** (`requires`), and contradictions — lives in an authored frame
(`truth_frame.json`). An element with no held piece behind it is simply not part
of the picture, not a gap counted against it. The model reports **picture** (how
many coherent elements the picture currently is), **coherence** (of those placed,
how many hold together — a dangling conclusion or a contradiction does not), and
**connectedness** (one puzzle, or several fragments).

```
$ python -m authorship truth
this picture currently is 4 coherent element(s) of the correct thread-web
  coherence    = 1.00 (of 4 placed, how many hold together as grounded, uncontested threads)
  connectedness = 1.00 (4 in the largest web; the ideal is one puzzle, not many)
  note: coherence is of the current picture - a fragment of the universal totality, never the whole truth.
$ python -m authorship truth --marginal information-framework
marginal of 'information-framework': 4 coherent element(s) of the picture rest on it
```

Coherence `1.00` does **not** mean "the whole truth" — it means the picture you
have *hangs together*; that picture is always a fragment of the universal
totality, which the framework approaches by weaving in more correct threads,
never asserts it has reached.

There are two coherence views. `truth` measures it against an *authored* frame;
**`coherence`** measures it straight from the ledger, with no frame — the threads
**emerge** from the record (lineage of derivations + independent corroboration by
overlap), and it reports how much of the whole forms one connected web vs islands:

```
$ python -m authorship coherence
corpus coherence = 0.75 (3/4 pieces in one web; 2 component(s) - the ideal is one puzzle)
  islands (not yet woven in): ['information-readme']
```

The two are honest precisely where they disagree: an emergent island the authored
frame happened to connect is the record telling the truth about its own structure.
The published [`MANIFEST.md`](MANIFEST.md) carries the corpus-coherence line in its
header, so the evidence record shows the whole web's structural health (and any
islands) at a glance.

**Contradictions** are declared, never auto-detected (attestation, not forensics):
`dispute a b` appends an attested, chained `contradiction` record — the
corpus-level sibling of a retraction, but it *contests two* pieces instead of
withdrawing one. While it stands, **both pieces are not definitively held** — they
leave the coherent picture, leave the corpus web, and their alignment truth
collapses — until a human resolves the fork (retract one side, or the
contradiction itself). The auditor records the disagreement and withholds
"definitively held"; it does not decide who is right.

### An algebra of concept units

Knowledge is not a flat list. A concept rests on the ones it presupposes —
"solving linear equations" stands on "combining like terms", which stands on
"algebraic expressions", down to "number". Declare those prerequisite edges and
the concept units stop being a list and become an **algebraic structure** — the
same lattice machinery the [rights axis](#the-rights-axis-license-enforced-on-derivation)
uses for licenses, turned on knowledge instead of rights.

A concept is identified with its **prerequisite closure** (itself plus everything
it transitively requires), and the operations are a lattice's:

| Operation | As | On closures |
|-----------|-----|-------------|
| **combine** | join `∨` | `closure(a) ∪ closure(b)` — to grasp both, hold the union of what they rest on |
| **common**  | meet `∧` | `closure(a) ∩ closure(b)` — the shared foundation both are built on |
| **precedes** | order `≤` | `closure(a) ⊆ closure(b)` — `a` is a prerequisite of `b` |

Closed sets are closed under union and intersection, so `(units, combine, common)`
is a bounded distributive lattice (empty concept as ⊥, the whole domain as ⊤). A
`Concept` exposes `|`, `&`, `<=`, so the algebra reads like algebra, and the laws
(commutativity, associativity, idempotence, absorption, the order↔ops bridge) are
tested, not assumed:

```python
from authorship import load_units
alg = load_units("concept_units.json")
alg.unit("variable") <= alg.unit("linear-equation")              # True — a prerequisite of
(alg.unit("quadratic-formula") & alg.unit("system-linear")).tip  # ['linear-equation']
```

```bash
$ python -m authorship concept order variable linear-equation
'variable' precedes 'linear-equation': it is a prerequisite of it (learning 'linear-equation' entails 'variable')
$ python -m authorship concept common quadratic-formula system-linear
common ['quadratic-formula', 'system-linear'] (meet - the shared foundation): 10 unit(s): ...
  rests on, in common, up to: ['linear-equation']
$ python -m authorship concept combine factoring radical
combine ['factoring', 'radical'] (join - rests on the union of both): 10 unit(s): ...
  learn in order: number -> operation -> ... -> factoring -> radical
$ python -m authorship concept depth linear-equation
'linear-equation' sits at depth 5 on the prerequisite scale (rests on 9 unit(s) across 5 layer(s))
```

The same humility the rest of the framework runs on applies. The operations are
**exact** — proofs about the structure — but the structure is an **authored map**
(`concept_units.json`, seeded with elementary algebra): it carries its provenance,
a proxy for the real shape of the subject, not the subject itself. And a malformed
order is **surfaced, never silently resolved** — a prerequisite **cycle** or a
**dangling** edge leaves the order undefined, so `concept check` (and the
constructor) report it rather than guess, exactly as two conflicting copyleft
terms surface in the license lattice. The derived readings — `learn in order`, and
`depth` (a unit's rank on the prerequisite scale: the longest chain of
prerequisites beneath it, roots at 0) — are descriptive, never a gate. `depth`
places the **idea** on the scale, never a person.

### The frontier — the open edge of the picture

The truth model deliberately *drops* an element with no held piece behind it — it
"is simply not part of the current picture, not a gap counted against it." The
**frontier** names what it drops, without changing the measure: the open questions
the coherent web has built up to but not yet placed. `frontier` reads two authored
maps at once —

- the **truth frame**: unplaced elements, split into those whose ground already
  coheres (*at the edge*) and those still resting on un-cohered ground (*beyond*),
  each with its **depth** along the thread of conclusions;
- the **concept lattice**: the furthest tips of the prerequisite map (its leaf
  units) by `depth` — the outer rim of the mapped subject.

```
$ python -m authorship frontier
frontier — open questions the coherent web reaches toward (described, never counted against truth):
  at the edge (ground beneath holds):
    [depth 2] absolute-external-time — How is absolute wall-clock time proven to a third party…?
              rests on: how-authorship-is-proven

concepts — the furthest tips of 'algebra', by depth (the lattice's edge):
    [depth 7] quadratic-formula    The quadratic formula
    [depth 7] system-linear        Systems of linear equations
    [depth 7] quadratic-factoring  Solving quadratics by factoring
    [depth 6] inequality           Linear inequalities
```

It is also a flag on `truth` (`python -m authorship truth --frontier`, the picture
edge only). Like everything in this region it is **descriptive, never a gate** — and
honest about its limit: the frontier is only as complete as the authored maps, the
open edges charted so far, never a claim to enumerate the unknown.

### Neutrality — the auditor's stance

The system **protects the integrity of current and future truth, but neither
impedes nor accelerates** the human work of reaching it. Concretely: every
measure here (`align`, `truth`) is **descriptive, never a gate**; the system
records and protects pieces but **never fabricates** them (the frame is authored,
not invented); and it never blocks a piece from being added. It guards the path
and the pieces — it does not walk the path for you.

Same idea from the command line (defaults to `authorship_ledger.jsonl`):

```bash
python -m authorship keygen                        # one-time: your signing identity
python -m authorship imprint framework.md --author "anise.damm" --title "My framework" --license CC-BY --sign
python -m authorship derive built-on-it.md --author "anise.damm" --title "Extension" --parents framework
python -m authorship attribute suspect.md          # where from / who / new? / still trustworthy?
python -m authorship retract framework --author "anise.damm" --reason "superseded"
python -m authorship dispute claim-a claim-b --author "anise.damm" --reason "they conflict"
python -m authorship resweep                        # what is retracted or lineage-tainted
python -m authorship manifest --out MANIFEST.md     # publish priority (then commit to anchor)
python -m authorship audit                          # one call: chain + signatures + standing + manifest
python -m authorship gates                          # the load-bearing integrity questions, one verdict each
python -m authorship questions                       # sort the integrity questions: signal (in-bounds) vs noise
python -m authorship anchor                         # verify each record's external anchor (git commit dates)
python -m authorship ots-stamp                       # anchor the head to Bitcoin time (OpenTimestamps; needs network)
python -m authorship status                          # one screen: signal + chain + standing + disputes + coherence + truth
python -m authorship streams                         # human vs mirror streams + parallelism
python -m authorship whoami                          # the identity bound to your keys (computer + cloud streams)
python -m authorship ratify --key .authorship_key    # root-sign your identity: authorise its delegated cloud key(s)
python -m authorship corroborate work.md --id identity:you  # the system's own read: does this resemble your corpus? (a proxy)
python -m authorship attest-session --account github:you --session <id>  # record the cloud stream's account-attestation (session: anchor)
python -m authorship constellation                   # all web sessions that roll up to one unified identifier + cloud key
python -m authorship verify-commit [HEAD]            # is a commit verifiably yours, and via which stream? (KEY-VERIFIED/DELEGATED/PROPOSED/...)
python -m authorship did                             # express your identity as a did:key + DID Document (W3C interop)
python -m authorship gauge input.txt                 # new? purpose? coherent? -> signal vs noise
python -m authorship trace <record-id>               # the thread: ancestors + descendants
python -m authorship find --source mirror --type code  # filter the record by any attribute
python -m authorship federate ../their_ledger.jsonl    # compare to another's: shared / unique / contested
python -m authorship cert <record-id> --out w.json   # export portable proof for one piece
python -m authorship verify-cert w.json --content file --pubkey <hex>   # verify it standalone
python -m authorship align draft.md                 # alignment = purpose x truth (per piece, descriptive)
python -m authorship accrue <record-id>             # alignment as it accrues (--history for the climb)
python -m authorship truth                           # truth as completeness of the frame (closer to 1?)
python -m authorship frontier                        # the open edge: unplaced picture elements + concept-lattice tips
python -m authorship concept order a b               # algebra of concept units: combine / common / order / depth
python -m authorship signal                          # signal = alignment(integrity) x direction(truth)
```

**On timestamps (read this).** The hash chain proves the *relative order and
immutability* of entries — you cannot backdate one without rewriting the whole
tail. It does **not**, alone, prove absolute wall-clock time; for that, anchor
the chain to a witness whose clock you do not control. Each record's
`external_anchor` is **verifiable**: `python -m authorship anchor` resolves a
`git:<sha>` anchor against the repo and reports the commit's date — a witnessed
lower bound on the record's age, and (once pushed) GitHub's clock, not yours.
RFC-3161 / OpenTimestamps anchors drop into the same `anchors.verify_anchor`
interface; where no such service is reachable they are reported as *unverified*,
never faked. The **OpenTimestamps hook is wired** (`python -m authorship ots-stamp`):
it submits the chain head's hash to public OTS calendars for a Bitcoin-anchored
timestamp — a witness *no party controls* — and is dormant only where the network
is blocked (it then reports so and fakes nothing). `created_claimed` is the
author's unverified assertion; `recorded_at` is what the chain attests. The design reasoning is in
[`docs/authorship-flow.md`](docs/authorship-flow.md); the step-by-step build
journal — a living document, imprinted alongside the code — is in
[`docs/build-flow.md`](docs/build-flow.md). A design sketch on the frontier —
recognising the person, not just the assertion, and folding commit verification
into web sessions via a dual-stream (cloud + computer) identity — is in
[`docs/identity-flow.md`](docs/identity-flow.md). The reasoning for expressing that
identity in open standards (DIDs + Verifiable Credentials) is in
[`docs/interop-flow.md`](docs/interop-flow.md).

The package is **pure standard library** — it adds no dependencies to the repo.
