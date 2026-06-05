# Thought flow — the information-integrity expansion

> Companion to [`docs/thought-flow.md`](thought-flow.md) (which captured the
> reasoning behind L1/L2/L3). This one captures the reasoning behind the
> proposed P1/P2/P3 expansion into provenance, rights, and attribution — in the
> order the ideas actually arrived, including the holes found on review. It is
> the *why* behind the specs, so the reasoning travels with them.

## 1. The question that started it

The prompt was: *should "integrity" also cover where information came from —
whether it was copied, taken from a private/hacked source, or too close to
prior work to go unacknowledged?* The instinct is sound: those things matter.
The danger is the word. "Integrity" already has a precise meaning, and loading
three more meanings onto it silently is the exact move the pipeline warns
against — letting a label stand for more than it has earned.

## 2. First cut: the word was carrying too much — three regimes

So the first move was to *split*, not merge:

- **R1 Data integrity** — is the data accurate, complete, consistent,
  uncorrupted? (What L1/L2/L3 already do.)
- **R2 Provenance & rights** — did we come by it lawfully; known source,
  license/consent present, not private/leaked? (Data governance & ethics.)
- **R3 Attribution & originality** — original, expanded, or reference, and is it
  acknowledged? (Similarity analysis.)

R2 and R3 are *not* data integrity. Naming them honestly is what keeps the
expansion from becoming the false-green it is supposed to prevent.

## 3. The cardinal limit: data does not reveal its own legitimacy

The decisive realisation. You cannot tell from the bytes that data was stolen,
or that a source was private. That fact lives in *carried metadata* attached at
ingestion, not in the content. From this one limit everything else follows:

> Absence of provenance is not innocence. A record with no license is not
> "clean by default"; it is *unverifiable* — a distinct, non-passing state.

## 4. The checkability spectrum

Given the limit, every concern had to be sorted by *how* it can be handled:
**gate** the binary/checkable (metadata present, source trusted, authenticity),
**describe** the measurable (similarity overlap — a score, never a verdict),
**defer to a human** the rest (is this fair use? was this hacked? is it
original?). The spectrum is the honest core: it decides what may block, what may
only describe, and what no machine may decide.

## 5. Reusing the spine: P1/P2/P3 mirror L1/L2/L3

The existing gate / observe / audit shape already encodes this discipline, so
the expansion reused it rather than inventing a new one:

- **P1 Provenance gate** = L1: blocks, but with a *three-state* outcome
  (PASS / BLOCKED / UNVERIFIABLE) because R2's whole point is that "unproven"
  is not "fine".
- **P2 Originality observation** = L2: describes overlap and *where* it lives,
  and crucially whether it is *acknowledged* — never a verdict.
- **P3 Rights-alignment audit** = L3: treats "trusted/licensed" and "low
  similarity" as proxies for *actually holding rights* and *originality*, and
  back-tests the gap. This is where alignment to the human values of IP and
  consent is *measured*, not assumed.

## 6. The recurring move: defer, and record the deferral

Resolving P1's open questions surfaced one pattern under all of them. Where the
gate cannot itself know a fact — is this authorization valid? is this source
trustworthy? is this derived record clean? — it must **defer to an accountable
owner and record the deferral**, never guess and never let the unknown pass.
The gate's job is not to be the authority on rights; it is to refuse to proceed
without one. (Hence: call-out validation, the two-person rule for non-public
sources, most-restrictive-wins composition, quarantine + adjudication queue.)

## 7. The holes found on review

A spec is only honest if it names what it has not yet solved. Re-reading
surfaced these, roughly in order of how load-bearing they are:

1. **Temporal blindness (the biggest).** P1 gates at *ingestion*, but rights
   change afterwards — consent revoked, license expired, source later revoked,
   right-to-erasure. Nothing re-validates data already passed and in use. The
   model needs **revocation propagation**: a way to re-gate or recall records
   when the trust that admitted them lapses. Gating is not a one-time event.
2. **Unit-of-analysis mismatch.** The existing pipeline is *tabular rows*; P2 is
   *document/text*; P1 metadata is "per record". Per-row provenance does not
   scale and often does not make sense — provenance naturally attaches at the
   *source/batch* level, with rows inheriting it. The model must define its unit
   and how provenance flows from batch to row.
3. **The provenance block is not tamper-evident.** P1 verifies the *content*
   digest but nothing signs the *metadata* itself, so `source_id` /
   `authorization_ref` could be forged. The provenance block needs its own
   integrity protection, or trust in it is unfounded.
4. **No record identity / event linkage.** P3 back-tests against later rights
   events, but the schema has no persistent **record id** to join a takedown
   back to what was ingested. Without it, P3 cannot attribute a violation to a
   source, and the `chain` is untraceable in practice.
5. **Registry topology is unspecified.** There are now three registry-shaped
   things (data-quality `proxy_registry.yaml`, the trusted-source registry, the
   rights proxies). Their number, relationship, and ownership must be defined,
   or they drift apart — the very failure `registry_l1_mismatches` exists to
   catch, one level up.
6. **PII detection gap.** `requires_consent` is declared *per source*; nothing
   catches personal data appearing in a source not marked as needing consent.
   Declared-consent is itself a proxy that needs a detector behind it.
7. **Orchestration of six layers is undefined.** P1 precedes L1, but where P2/P3
   sit relative to L1/L2/L3 in one pass is unstated.

> These are recorded, not yet resolved. Implementation starts at **P1**, the
> most checkable layer — and even P1's first cut must at minimum carry a
> **record/batch identity** and treat provenance at a granularity that admits
> later **re-gating**, so holes 1, 2 and 4 are not designed out of reach.

## The through-line

> The expansion is the same discipline pointed at a harder question. Where
> classical integrity asks *is the data correct*, this asks *did we come by it
> rightfully, and do we attribute it honestly* — and answers it the only honest
> way: gate what can be verified, describe what can only be measured, defer what
> only a human can decide, and never mistake the absence of a flag for the
> presence of a right.
