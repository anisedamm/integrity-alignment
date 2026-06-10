# Thought flow — the authorship / "this was mine first" layer

> Third companion to [`thought-flow.md`](thought-flow.md) (L-layers) and
> [`information-integrity-thought-flow.md`](information-integrity-thought-flow.md)
> (P-layers). This captures the reasoning behind the authorship/IP layer in the
> order it actually arrived, including the holes a review forced open. The design
> itself is in [`authorship-attestation.md`](authorship-attestation.md).

## 1. The question

*How do you make "this was mine first" something a stranger can verify and a
forger cannot fake?* The wish behind it — "restrict use of my concept to me" — is
partly unattainable (you cannot own an idea), so the first move was to separate
**what is achievable** (provable authorship + precedence of your expression) from
**what is not** (a monopoly on the concept). Honesty about that boundary is the
foundation, not a footnote.

## 2. The decomposition that made it tractable

"Mine first" looked like one claim; it is **four**, each needing a *different*
primitive:

- **WHAT** — exactly this content → a content hash.
- **WHO** — I made it → an asymmetric signature.
- **WHEN** — before anyone else → an external timestamp I cannot back-date.
- **UNCHANGED** — the record was not edited later → an append-only hash chain.

The whole is only as strong as the *weakest* of the four. Most homemade
"copyright" schemes nail WHAT and WHO and quietly fail WHEN and UNCHANGED — which
are the two that actually decide disputes. Naming the four kept us from that
trap.

## 3. WHAT first — and the subtlety a review forced open

Content fixation looked trivial (just hash it). It is not. A fingerprint is the
floor everything else stands on, so **a collision is a forgery primitive**: if
two different works can share a fingerprint, every signature and timestamp above
it is worthless. The review found three real ways the first cut leaked:

1. **No domain separation** — a string `"abc"` hashed the same as the bytes
   `b"abc"`, and the text `"[1,2]"` collided with the list `[1,2]`. Fixed by
   tagging each input class before hashing, so the spaces are disjoint.
2. **Exact vs. canonical are different claims.** Normalizing unicode (NFC) and
   line endings makes "café typed two ways" match — good for *dedup*, but it
   *widens* the equivalence class, so it cannot back a "these exact bytes" claim.
   Resolved by splitting **`raw_digest`** (exact bytes — the authorship binding,
   the thing you timestamp) from **`content_digest`** (canonical — for matching),
   and never conflating them.
3. **Determinism hazards** — `NaN`/`Infinity` serialized to non-portable tokens,
   so a verifier on another stack couldn't re-derive the fingerprint. Now
   rejected outright; algorithm agility was also made to *bind* every hash
   (`fingerprint`) so the strong one can't be dropped after a future break.

The lesson echoes the rest of the project: the cheapest-looking layer (a hash)
hid the load-bearing decision (exact vs. canonical), and getting it wrong would
have silently voided everything above it.

## 4. WHO — why a shared secret is not enough

The pipeline already "signed" with HMAC. But HMAC is a *shared secret*: the
verifier holds the same key, so it proves *tamper-evidence*, not *authorship* —
anyone who can verify could also forge. "Mine" needs **non-repudiation**:
asymmetric signatures (Ed25519), where only the private-key holder could have
signed and anyone verifies with the public key. The key only says "the holder of
K signed this"; binding K → *Anise Damm* is an out-of-band act (publish the
public key where only you can). And the authorship metadata (`originator`,
`created_on`) must be **bound into the signature**, or it is unsigned text a
forger can edit while the signature still verifies.

## 5. WHEN — your own clock is worth nothing

The decisive realisation for "first": a timestamp is only evidence if it comes
from a source you **cannot back-date**. Your own database/clock proves nothing.
So WHEN must be anchored externally — and, since any single authority can be
coerced or disappear, anchored to **multiple independent** sources (Bitcoin via
OpenTimestamps, an RFC-3161 TSA, a witnessed public git push), with WHEN defined
as the earliest time provable from *any surviving* anchor. And the anchor must
wrap the **signature at signing time**, so a key leaked in 2030 doesn't
retroactively poison signatures provably made — and anchored — in 2026.

## 6. UNCHANGED, and the verifier that makes it real

Tamper-evidence is an append-only hash chain: each entry commits to the previous,
so the past cannot be edited or reordered without breaking every hash after it.
Git is already exactly this (a signed Merkle DAG) — a large part of the system is
`git commit -S` + a public remote. But the property that makes the whole thing
"ultimate" is **independent verifiability**: the output must be a portable proof
bundle a stranger checks with standard tools, *without trusting our software*.
Until that verifier exists, "verifiable" is an assertion, not a fact — so it is
the make-or-break deliverable.

## 6a. Two roles, and the correction that made the model stronger

A proposal arrived for a "mirror": the human enters original knowledge, the
machine builds the code, and the built work is recorded as the *machine's*. The
instinct — separate the **source** from the **construction** — was right and
buildable. But one premise had to be corrected, and correcting it *strengthened*
the protection rather than weakening it: **an AI cannot own or author IP** (it is
not a legal person, and purely machine-generated expression generally isn't
copyrightable). "The code is the machine's property" is not possible.

So the model keeps the mirror but relabels the roles honestly:

- **originator** — the human source of the knowledge (the protectable IP).
- **constructor** — the building agent, recorded as a *provenance fact* ("who
  built it"), never an owner.

Attributing construction to the tool transfers nothing to the tool; it documents
how the work was made and leaves the **originator as the sole, unambiguous locus
of protection**. Every `construction` carries `derived_from` lineage to the
`concept` it was built from, so any built artifact — through any chain of further
constructions — reflects back to its human source (`concept_roots` /
`attributed_source`), tamper-evident in the append-only ledger. The honest
version is the better failsafe: the system asserts *"built by X, sourced from
you"* and protects *you as the source* — which is exactly, and only, what the law
actually protects.

## 7. The honest limits as a design principle

The same discipline as the rest of the project: gate the checkable, attest the
provable, reserve judgment for humans. Concretely —

- **Priority ≠ exclusivity.** You can prove *you* had it at T; never that another
  person copied rather than independently created. Monitoring finds copies; it
  never proves copying.
- **Ideas are not ownable** — only your expression and its precedence.
- **Crypto is evidence, not judgment** — it makes facts unforgeable; people and
  courts still decide meaning. It does not replace copyright registration; it is
  the contemporaneous evidence that makes registration credible.

## 8. Build order, and a sandbox reality

Strongest-first, and fixity-first because a colliding fingerprint voids
everything above it: **WHAT (done, hardened)** → WHO → UNCHANGED → WHEN. One
practical note recorded honestly: **Ed25519 cannot run in this build sandbox**
(the crypto backend can't load), so the asymmetric layer is specified and the
signing seam left pluggable, but its crypto is deferred to an environment that
can execute and test it. The dependency-free backbone — hardened fixity, the
append-only ledger, Merkle aggregation, and the portable verifier — is built
first, and Ed25519 slots into the existing `verify_signature` seam when it can.

## The through-line

> The pipeline already refuses to assume legitimacy, originality, or rights. This
> layer refuses to assume authorship too — making "this was mine, exactly this,
> as of this date" a fact a stranger can verify and a forger cannot fake, while
> staying honest that precedence is evidence of priority, not a monopoly on the
> idea.
