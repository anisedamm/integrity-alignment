# Information integrity — an expanded model (design spec)

> Status: **implemented** across `integrity_pipeline/` (p1_provenance,
> provenance_store, rights, p2_originality, p3_rights_audit, quarantine,
> expansion). This document defines the expanded notion of "integrity" and the
> lines it must not blur, so each concern lands in the right layer with honest
> limits. The "honest limits" throughout remain accurate.

The existing pipeline (`integrity_pipeline/`) does **data integrity** in the
classical sense. This spec asks whether "integrity" should also cover *where
information came from, whether we had the right to it, and whether it is
honestly attributed* — and concludes: yes, but only if those are named and
separated, never collapsed into one word.

---

## 1. Three regimes, deliberately kept apart

The motivating questions ("was it copied?", "was the source private/hacked?",
"is the language original or too close to prior work?") span **three distinct
regimes**. The project may span all three, but the code must never conflate
them — each has a different definition, a different evidence source, and a
different failure mode.

| Regime | Question | Field it belongs to | Implemented in |
|--------|----------|--------------------|----------------|
| **R1 — Data integrity** | Is the data accurate, complete, consistent, valid, uncorrupted across its lifecycle? | data engineering | **L1/L2/L3** |
| **R2 — Provenance & rights** | Did we come by this lawfully? Known source, license/consent present, not private/leaked? | data governance & ethics | **P1 + spine + D1** (p1_provenance, provenance_store, rights) |
| **R3 — Attribution & originality** | Is this original, expanded from prior work, or a reference to widely-published material — and is it acknowledged? | attribution / similarity analysis | **P2 + P3** (p2_originality, p3_rights_audit) |

The single most important sentence in this document:

> **R2 and R3 are not data integrity.** They are adjacent, they matter, and the
> project may choose to own them — but calling them "integrity" without this
> distinction would be the same error the pipeline already warns against:
> letting a word stand for more than it has earned.

---

## 2. The cardinal limit: data does not reveal its own legitimacy

Before any design, accept what is *not knowable from the data itself*:

- **You cannot tell from the bytes whether information was obtained lawfully,
  or whether its source was private or hacked.** Nothing in the content says
  "I was taken without permission." That fact lives in **carried provenance
  metadata** — a license, a consent record, a chain of custody — which must be
  *attached and protected at ingestion*, never reconstructed after the fact.
- **"Too close to pre-existing work" is undecidable without a reference
  corpus** to compare against, and the "too close" line is itself a threshold —
  i.e. a *proxy*, with false positives (legitimate quotation, common phrasing)
  and false negatives (laundered paraphrase). This is the project's existing
  Goodhart problem in a new costume.
- **"Original vs expanded vs reference" is frequently a human judgment** — fair
  use, transformative work, common knowledge. Partly scoreable, not decidable.

This yields the governing principle for the whole expansion:

> **Absence of provenance is not innocence.** A record with no license is not
> "clean by default"; it is *unverifiable*, which must be treated as a distinct,
> non-passing state — never silently waved through.

---

## 3. The checkability spectrum

Every concern must be sorted into one of three handling modes. This is the
honest core of the design — it decides what may *block*, what may only
*describe*, and what may only be *flagged for a human*.

| Concern | Mode | Why |
|--------|------|-----|
| Source metadata is present (license, consent, origin) | **Gate** (block) | Binary, mechanically checkable |
| Source is on a trusted / licensed allow-list | **Gate** (block) | Lookup against a maintained registry |
| Cryptographic authenticity (signature/checksum matches claimed source) | **Gate** (block) | Deterministic when metadata exists |
| Text similarity / overlap with a reference corpus | **Describe** (score, never verdict) | A measurement, not a determination |
| "Private/hacked" status | **Flag for human** | Not inferable from content; needs external evidence |
| Original / expanded / reference classification | **Describe + flag** | Partly scoreable, ultimately judgment |
| "Is this plagiarism / IP theft / fair use?" | **Human only** | A legal/ethical determination, not a metric |

The rule that falls out, carried directly from the existing design:

> **Never let a similarity score masquerade as a verdict of theft or
> originality** — the exact analogue of "never let a verdict masquerade as
> understanding." `0.87 overlap with source X` is an *observation*; "this is
> plagiarised" is a *judgment* a person must make.

---

## 4. Mapping onto the layered architecture

The existing gate / observe / audit shape is the right structure; the expansion
adds a parallel set of layers (names provisional), each obeying the same
contract as its R1 counterpart.

- **P1 — Provenance gate** *(blocks, like L1).* Require every record to carry
  source + license/consent metadata; verify the source against a trusted-source
  registry. Missing or untrusted provenance does not pass — it is marked
  *unverifiable* and blocked (or quarantined), never defaulted to clean.
  Detailed design: [`p1-provenance-gate.md`](p1-provenance-gate.md).

- **P2 — Originality observation** *(never blocks, never judges, like L2).*
  Compare content against a supplied reference corpus; emit similarity scores
  and the locations of overlap as a *description*. It surfaces "where the
  surprises live"; a human or downstream policy decides what the overlap means.
  Detailed design: [`p2-originality-observation.md`](p2-originality-observation.md).

- **P3 — Rights alignment audit** *(watches a proxy, like L3).* Treat
  "license/consent present" as a **proxy** for "we actually have the right to
  use this," and "low similarity" as a **proxy** for "original/acknowledged."
  Register each in `proxy_registry.yaml` with provenance and a review date, and
  back-test the gap between the proxy and the real objective — because a green
  "license present" can still sit on top of a missed right (consent revoked,
  license misapplied). Same anti-Goodhart suspicion, new objective.
  Detailed design: [`p3-rights-alignment-audit.md`](p3-rights-alignment-audit.md).

This keeps the expansion faithful to the project's spine: **gate the checkable,
describe the fuzzy, distrust the proxy.**

---

## 5. Design rules (extending the original three)

The README's three rules carry over and gain three more:

4. **Provenance is carried, attributed, and protected — and its absence is a
   block, not a pass.** Legitimacy lives in metadata you attach at ingestion;
   if it is missing, the state is *unverifiable*, a first-class non-passing
   outcome.
5. **Similarity is described, never adjudicated.** P2 emits scores and
   locations; the determination of plagiarism, fair use, or theft is reserved
   for a human, with the score as evidence — not a verdict.
6. **Respect for IP, consent, and attribution is an explicit alignment target.**
   It is declared, like every threshold, as a registered proxy for a stated
   human value — not assumed, and continuously audited for drift from that
   value.

---

## 6. What this model explicitly does NOT claim

Stated plainly so no layer over-promises:

- It **cannot detect that information was stolen** from content alone. It can
  only detect *missing/untrusted provenance* and *similarity to known work*.
- **Similarity is not plagiarism.** High overlap can be quotation, citation, or
  shared common knowledge; low overlap can hide laundered paraphrase.
- **Originality classification is advisory.** "Original vs expanded vs
  reference" is a scored hint plus a human decision, not a settled label.
- **Legal determinations are out of scope.** Copyright, consent validity, and
  fair use are for people (and lawyers), informed by — not replaced by — these
  signals.

---

## 7. What must be decided before any code

Open questions, each of which is a design fork, not an implementation detail:

1. **Metadata schema** — what provenance fields every record must carry
   (source id, license, consent reference, acquisition method, timestamp).
2. **Trusted-source registry** — who maintains the allow-list of recognised /
   licensed sources, and how its entries get provenance and review dates (it is
   itself a proxy registry).
3. **Reference corpus** — what P2 compares against, who supplies it, and the
   licensing of the corpus itself (the comparison data has the same R2 problem).
4. **Thresholds are proxies** — every similarity / originality cut-off must be
   registered, calibrated, and review-bound, exactly like the L1 thresholds.
5. **Human-review hooks** — where the "flag for human" outcomes go, and who is
   accountable for the judgments the system refuses to make.

---

## 8. Revision after review — the persistence & identity spine

A design review found one structural gap beneath the rest: **the P-layers were
written as stateless, ingestion-time checks but promise stateful, longitudinal
guarantees** (revocation propagation, takedown back-tracing, windowed audits).
A gate that runs only at ingestion cannot honour a promise about a consent
revoked next month. The fix is to treat the P-layers as operations over a
**persistent provenance store of identified records**, not filters bolted
before L1. Concretely:

- **Record identity is mandatory.** Every record carries a stable `record_id`
  (and `derived_from` lineage) so a later rights event can be joined back to it
  and derivations traced forward. Without this, §4's P3 and revocation
  propagation are unimplementable.
- **Provenance attaches at source/batch granularity; rows inherit.** Per-row
  resolver call-outs do not scale. The unit of provenance is the batch/source;
  P2 operates on a *different* unit (documents/spans) and does not share L1's
  row model — they must not be conflated.
- **Gating is idempotent and repeatable, not one-shot.** P1 is a pure function
  of (provenance + current registry), so a scheduled **re-gating sweep** over
  the store re-evaluates already-ingested records when trust changes (source
  revoked, consent withdrawn, license expired). Downstream artifacts trained on
  a now-revoked record need an explicit **taint/propagation policy** (retrain
  trigger, quarantine of derivatives, or logged residual-risk acceptance).
- **The provenance block is signed, not just the content.** Authenticity must
  bind the *claims of origin* (`source_id`, `access_class`, `authorization_ref`,
  content digest, `record_id`) under the source's key — otherwise a content-valid
  digest with a forged origin passes.
- **P3 is out-of-band.** It is a scheduled, event-driven audit over the store,
  not a stage in the synchronous per-batch pass; its alarms are a *lower-bound
  drift indicator* (surfaced events only), never a compliance rate.
- **Registry map.** Three governed artifacts, related but distinct:
  `proxy_registry.yaml` (data-quality proxies + audit_config), the
  **trusted-source registry** (R2), and the **rights-proxy registry** (R3). Each
  needs `review_due` enforcement extended to cover it — today's
  `governance.reviews_overdue` only reaches the first.
- **Jurisdiction is a field, not an afterthought.** A PASS is scoped to the
  jurisdictions a record's rights actually cover; a global green is dishonest.

These are recorded as the **build order**: the persistence + identity + re-gating
spine precedes the cleverness of any single layer. The remaining content holes
(PII detection behind declared-consent; `acknowledged_fraction` as its own
calibrated proxy; corpus versioning; availability/blast-radius budget; bounding
the D4 re-classification exception) are tracked in the per-layer specs and
[`information-integrity-thought-flow.md`](information-integrity-thought-flow.md)
§7.

## 9. The affirmative half — information expansion

Everything above is a gate that says *no* to misuse. The system is only honest
if it also says *yes* to legitimate growth: it protects original knowledge and
the rights around pre-existing knowledge, but it **does not hinder the
development of new knowledge.** Theories and frameworks can be built on cleared,
attributed, properly-licensed inputs; the result is admitted and is itself
protected. This is specified in
[`information-expansion.md`](information-expansion.md) and made concrete by
`expansion.derive_provenance` (new work inherits its inputs' clearance, records
lineage, must acknowledge what it built on, and gets its own protected identity).
Integrity is a floor under knowledge, not a ceiling on it.

## The through-line

> Classical integrity asks *is the data correct?* This expansion asks *did we
> come by it rightfully, and do we attribute it honestly?* Those are real and
> worth owning — but they are governance and attribution, not integrity, and
> the only way to hold them honestly is the same way the pipeline already holds
> a green check: gate what can be verified, describe what can only be measured,
> reserve judgment for what only a human can decide — and never let the absence
> of a flag be mistaken for the presence of a right.
