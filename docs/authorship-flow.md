# Authorship flow — recognising a framework as someone's, and proving when

This is the companion to [`thought-flow.md`](thought-flow.md). That document
worked out why a data check is a *proxy* for correctness. This one applies the
same lens to a different question — **whose work is this, and since when?** —
and arrives at the `authorship/` package. The reasoning is in the order the
ideas arrived.

## 1. Two questions that are usually collapsed

"Is this my framework?" actually hides three separate questions, and answering
them with one number is where attribution goes wrong:

| Question | What answers it | What it can prove |
|----------|-----------------|-------------------|
| Has it been **tampered with**? | a cryptographic hash of the bytes | exact identity — unforgeable |
| Does it **derive from** my work? | similarity of fingerprints | resemblance — a *proxy*, never proof |
| Did I author it **first**? | a timestamped, chained ledger | order of record — proof only as far as its anchor |

The framework keeps these in three different places (`fingerprint.py`,
`recognise.py`, `ledger.py`) precisely so a weaker claim can never borrow the
authority of a stronger one.

## 2. A similarity score is a proxy for authorship

This is the same move as the data pipeline. A recogniser compares fingerprints
and returns a number. That number is evidence of **derivation**, but authorship
is the real objective, and the two come apart in both directions:

- Two people can independently arrive at similar phrasing (false positive).
- A determined copier can paraphrase past any threshold (false negative).

So a high similarity earns *suspicion in your favour*, not a verdict. The
recogniser says `RECOGNISED ... a proxy for authorship, not proof` — and the
word "proof" is reserved for the one case that earns it: a hash-identical
`VERBATIM` match. Keeping "proof" and "proxy" in different words is the whole
discipline, carried over from "never let a verdict masquerade as understanding."

## 3. The threshold is authored and calibrated — like every other threshold

The recognition line (`RECOGNITION_THRESHOLD = 0.2` over distinctive 3-word
phrasing) is not innate to the data. A human chose it, and chose it to favour
*recall* — flag a possible derivation for review rather than miss it silently —
because tier 2 is explicitly evidence for a human, not an automated verdict.
That is exactly the "authored, calibrated compromise" of `thought-flow.md` §3,
and it belongs in a registry/review cycle for the same reason the L1 thresholds
do.

## 4. What a timestamp does and does not prove

The ledger documents authorship "with timestamps", but a timestamp is itself a
proxy for *when something really existed*, and a local clock can lie. So the
ledger is built to be honest about exactly how much it establishes:

- **Tamper-evidence (earned locally).** Every record is hash-chained to the one
  before it (`prev_hash` → `entry_hash`). Altering or reordering any past entry
  changes its hash and breaks every link after it, which `verify()` detects.
  This *proves the relative order and immutability* of the entries.
- **Absolute time (only as good as the anchor).** Relative order is not a
  wall-clock proof on its own. To upgrade it you bind the chain to a witness
  whose clock you do not control: commit the ledger to git (its commit graph is
  an independent, externally-timestamped record), or attach an RFC-3161 /
  OpenTimestamps token in `external_anchor`. The seed records anchor to the git
  commit they were recorded against — a real lower bound on their age.
- **`created_claimed` vs `recorded_at`.** The author's stated creation date is
  an *unverified assertion*; the system's `recorded_at` is what the chain
  actually attests. They are stored as separate fields so the two are never
  quietly merged.

## 5. The false-green lesson, again

`thought-flow.md` §5 told the story of a local test that went green by
measuring the wrong condition. The authorship version of that trap is **reading
a similarity score as a verdict** — letting "0.9 similar" become "0.9 his." The
guard is structural, not a footnote: the recogniser literally cannot emit the
word "proof" for a similarity match, and the ledger literally cannot claim a
wall-clock time it has not anchored. The honest framing is enforced by the
types, not left to the reader's goodwill.

## The through-line

> Integrity is a hash and is proof. Authorship is a similarity and is a proxy.
> A timestamp is an order and is proof only as far as its anchor. Document all
> three — but never let the proxy wear the proof's clothes.

This is the same spine as the data pipeline: tell the truth about which of your
signals is a measurement and which is a substitute, and keep watching the gap
between them.
