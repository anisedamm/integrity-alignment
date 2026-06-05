# P2 — Originality Observation (design spec)

> Status: **implemented** in `integrity_pipeline/p2_originality.py`. The R3
> (attribution & originality) analogue of L2, drilling down from
> [`information-integrity-spec.md`](information-integrity-spec.md) §4. Like L2,
> P2 **describes, never judges, never blocks.**

---

## 1. The one rule that defines P2

> **P2 emits measurements, never verdicts.** "0.87 overlap with source X over
> these spans" is an observation. "This is plagiarism" is a judgment a human
> makes. P2 produces the first and is forbidden from producing the second.

This is "never let a verdict masquerade as understanding" applied to
originality: a similarity score is *understanding* (what the data is like), not
a *verdict* (whether a right was violated).

---

## 2. The insight that makes P2 useful: overlap is not the signal — *unacknowledged* overlap is

Your concern was "too close to pre-existing **to not be acknowledged**." That
phrase contains the key distinction P2 is built around:

- High overlap **inside quotation/citation** = a *reference* — legitimate,
  acknowledged use of known published material.
- High overlap **with no acknowledgement** = the thing to surface — possible
  unacknowledged derivation.

So P2 measures two things together: **how much** overlaps, and **whether the
overlap is acknowledged.** Overlap alone is noise; overlap *minus*
acknowledgement is the signal. Reporting only the first would flag every honest
quotation as suspect.

---

## 3. Why one similarity metric is not enough

No single measure catches what matters, so P2 computes several complementary
signals and reports them side by side:

| Signal | Catches | Misses alone |
|--------|---------|--------------|
| **Lexical overlap** (n-gram / shingling / fingerprinting) | near-verbatim copying | paraphrase, translation |
| **Semantic similarity** (embeddings / cosine) | laundered paraphrase, reworded ideas | nothing — but high false-positive on common topics |
| **Structural / citation detection** | whether overlap sits inside quotes or references | the content itself |

Reporting them separately is deliberate: a high *lexical* + low *semantic* hit
reads differently from high *semantic* + low *lexical* (the latter is the
"expanded from prior work" case you named). Collapsing them into one number
would destroy exactly the distinction the three categories need.

---

## 4. Output: an Observation, never a flag

P2 returns a description shaped like L2's `Observation`:

| Field | Meaning |
|-------|---------|
| `max_similarity` + `matched_sources` | strongest overlap and against what |
| `overlap_spans` | *where the surprises live* — which passages match which sources |
| `acknowledged_fraction` | share of overlap falling inside quotes/citations |
| `lexical_score` / `semantic_score` | the separate signals from §3 |
| `originality_estimate` | a single advisory score, explicitly labelled advisory |
| `category_hint` | a *descriptive* lean (see §5), with confidence, never a label |

No `pass`/`fail`. P2 cannot block; it informs a human or a downstream policy.

---

## 5. The three categories — as hints, not labels

The original / expanded / reference taxonomy you asked for becomes a
**descriptive lean with confidence**, not a decision:

| Pattern | Descriptive hint |
|---------|------------------|
| Low lexical + low semantic overlap | likely **original** |
| High overlap, high `acknowledged_fraction` | likely **reference** (acknowledged) |
| High semantic + low lexical, low acknowledgement | possibly **expanded-from prior** → flag for human |
| High lexical, low acknowledgement | possibly **unacknowledged copying** → flag for human |

The two "flag for human" rows are the whole point: P2's job is to *route the
ambiguous cases to a person*, with the evidence attached — not to settle them.

---

## 6. The corpus is not free — it has P1's problem

P2 compares against a reference corpus, and **that corpus is itself R2 data**:
it must be licensed and provenance-tracked, or P2 launders a rights problem
into its own operation. The corpus must clear P1 before P2 may use it. This is
recursive on purpose — there is no comparison data that escapes the provenance
question.

---

## 7. Honest limits

- **Similarity is not plagiarism.** High overlap can be quotation, shared
  idiom, or genuine common knowledge; low overlap can hide skilled paraphrase.
- **Recall is bounded by the corpus.** P2 can only find overlap with what it can
  see; copying from an unindexed private source is invisible to it (and is P1's
  concern, not P2's).
- **Every threshold is a proxy.** "Above 0.8 similarity" is an authored line
  with false positives and negatives — registered, calibrated, and review-bound
  like all the others, and audited by P3.
- **`category_hint` is advisory.** It biases a human's attention; it does not
  replace the human.
- **Quotation detection is paired double/curly quotes only.** Straight single
  quotes are *not* treated as quotation, because apostrophes in contractions
  ("it's", "don't") would otherwise bracket whole phrases as "quoted" and
  inflate `acknowledged_fraction` — masking copying. The trade is that a rare
  single-quoted citation reads as unacknowledged; richer reference detection
  (footnotes, "(Author, year)", blockquotes) is future work.
- **Whole-text containment misses small partial copies.** A short verbatim
  passage inside a long original document scores low overall; passage/sliding-
  window similarity is the expansion that catches it.
- **`acknowledged_fraction` is itself a proxy, not a clean measurement.**
  Detecting whether overlap sits inside a quote/citation is noisy (varied
  styles, distant citations) and *undefined for non-prose/tabular data*. Since
  every category hint in §5 pivots on it, it must be a **registered, calibrated
  proxy with stated error rates** (audited by P3), and reported as `n/a` where
  there is no notion of quotation.
- **The corpus is a moving snapshot.** Yesterday's "original" can overlap
  tomorrow's larger corpus; P2 needs corpus **versioning** and a re-observe
  trigger, or its originality reading silently goes stale (the temporal blind
  spot of §1-of-the-thought-flow, on the P2 side).

---

## The through-line

> P2 does not decide whether something was copied. It measures how much a piece
> overlaps known work, whether that overlap is acknowledged, and *where* — and
> hands a person the cases that only a person should judge. Its value is not a
> verdict but a well-aimed question: *"this passage is very close to that one
> and isn't cited — is that intended?"*
