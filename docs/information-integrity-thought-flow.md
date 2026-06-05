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

## 7. The hole under the holes (found on review)

Re-reading — and an independent adversarial review — surfaced one structural
gap that *generates* most of the others:

> **The specs describe stateless, ingestion-time checks but promise stateful,
> longitudinal, rights-tracking guarantees.** Revocation propagation, takedown
> back-tracing, and P3's windowed audit all require a *persistent provenance
> store with stable record identity* — which the design never introduces, and
> the existing substrate (a one-shot function over a DataFrame, keyed only by
> `user_id`) does not have. A gate that runs only at t=0 cannot honour promises
> about t+90 days.

The specific holes, reconciled and ordered by how load-bearing they are:

1. **No re-gating mechanism (the biggest).** P1 gates at *ingestion*, but rights
   change afterwards — consent revoked, license expired, source revoked,
   right-to-erasure. There is no "next run" over records already ingested and
   embedded in a model/table. Needs a **standing re-gating sweep** over a
   persistent store, plus a **downstream taint/propagation model** (what happens
   to a trained artifact when an input is revoked).
2. **No persistent record identity → P3 and re-gating are unimplementable.** The
   schema has `source_id` (shared) and `integrity_digest` (changes under any
   transform) but no stable **`record_id`** to join a later takedown back to an
   ingested record, nor `derived_from` lineage to trace derivations forward.
3. **The provenance block is not tamper-evident.** Authenticity verifies the
   *content* digest, but the *metadata* (`source_id`, `access_class`,
   `authorization_ref`) is unsigned and attacker-controlled — a content-valid
   digest with a forged origin sails through. The source must **sign the
   provenance block**, not just the content.
4. **Unit-of-analysis mismatch.** Existing pipeline = tabular rows; P1 attaches
   ~9 fields + resolver call-outs *per row* (millions of external calls per
   batch); P2 works on *documents/spans*. The unit is never chosen. Provenance
   should attach at **source/batch** level (rows inherit); P2 is a different,
   text-document unit and must stop pretending to share L1's row model.
5. **Orchestration undefined.** Only P1's slot is fixed (before L1). P2 needs
   its own stage/unit; **P3 cannot be a per-run task** — its ground truth is
   lagging, so it is an **out-of-band, scheduled, event-driven** audit over the
   store, not a stage in the synchronous pass.
6. **P3's target is circular and survivorship-biased.** "Rights-event rate ≤
   baseline" needs the rate *no problem materialised*, but only *surfaced*
   violations are observed. P3 yields a **lower-bound drift indicator only**,
   not a compliance rate; `baseline` must be a concrete trailing surfaced-event
   rate, and proactive sampling is needed to counter survivorship.
7. **`acknowledged_fraction` is itself an unowned proxy.** Every P2 category hint
   pivots on detecting quotes/citations — noisy, and undefined for non-prose.
   It must be a registered, calibrated proxy with stated error rates, not
   presented as a clean measurement.
8. **PII detection gap.** `requires_consent` fires only on a *source label*;
   undeclared personal data (free-text, scraped PII) is waved through. Needs a
   content-level, descriptive PII detector that routes to human review.
9. **Registry topology unspecified.** Three-plus registry-shaped things
   (`proxy_registry.yaml`, trusted-source registry, rights proxies) with
   undefined relationships, and `reviews_overdue` only reaches the existing
   file. The map and the governance scope must be drawn.
10. **Availability / laundering edges.** Fail-closed + most-restrictive-wins +
    resolver-outage→UNVERIFIABLE can quarantine an arbitrary fraction of a batch
    with only a human queue as exit (no SLA, untenable at scale) — needs a
    blast-radius budget and resolver-degradation fallback. And D4's "re-classify
    a transformed derivation by human review" reopens the laundering path it
    exists to close — it must be bounded (logged, two-person, non-transitive).

Lower-priority, same roots: **jurisdiction** (rights are region-specific; a
global PASS may be illegal somewhere) and **corpus staleness** (yesterday's
"original" overlaps tomorrow's corpus with no re-observe trigger — temporal
blindness on the P2 side).

## 8. The fix direction: build the spine before the layers

The honest consequence: **persistence + record identity + re-gating is the
spine, and it comes first.** P1/P2/P3 are not stateless filters bolted before
L1; they are operations over a *provenance store* of identified records that can
be revisited as trust changes. The specs were adjusted accordingly (see
`information-integrity-spec.md` §8), and **even P1's first implementation carries
a `record_id`, attaches provenance at batch granularity, and is a pure function
of (provenance + current registry) so re-running re-gates** — so holes 1, 2 and
4 are not designed out of reach on day one.

## The through-line

> The expansion is the same discipline pointed at a harder question. Where
> classical integrity asks *is the data correct*, this asks *did we come by it
> rightfully, and do we attribute it honestly* — and answers it the only honest
> way: gate what can be verified, describe what can only be measured, defer what
> only a human can decide, and never mistake the absence of a flag for the
> presence of a right.
