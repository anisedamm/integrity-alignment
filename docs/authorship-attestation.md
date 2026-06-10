# Authorship attestation — the "this was mine first" layer (design)

> Status: **design + foundation in progress.** The content-fixation primitive
> (`integrity_pipeline/canonical.py`) is built; the cryptographic authorship,
> append-only ledger, and external anchoring are specified here and built in
> phases. This document is the full picture and the honest limits.

The provenance pipeline (P1/P2/P3) protects *rights and attribution within the
system*. This layer adds **defensible authorship and precedence** — evidence
that an original work was *yours, exactly this, before anyone else* — strong
enough to stand up to a stranger's independent verification.

---

## 1. "Mine first" decomposes into four independent claims

Every authorship/priority claim secretly bundles four assertions, each needing a
*different* primitive. Conflating them is why most schemes are weak.

| Claim | Question | Primitive | Status |
|-------|----------|-----------|--------|
| **WHAT** | exactly *this* content | content hash over canonical bytes | **built** (`canonical.py`) |
| **WHO** | *I* made it | asymmetric signature (Ed25519) | phase 2 |
| **WHEN** | *before* anyone else | external timestamp you cannot back-date | phase 4 |
| **UNCHANGED** | the record was not edited later | append-only hash chain | phase 3 |

The strength of the whole is the *weakest* claim. Homemade schemes usually nail
WHAT and WHO and fail WHEN and UNCHANGED — the two that actually win disputes.

---

## 2. Threat model — what it must survive

1. **Plagiarist copies, claims authorship** → your signature + earlier timestamp.
2. **Forger back-dates a fake** → defeated *only* by a timestamp source you
   cannot back-date (your own clock/DB is worthless as evidence).
3. **Tamperer edits the ledger later** → append-only hash chain breaks on edit.
4. **Key thief signs as you** → hardware key custody + *timestamped* old
   signatures stay valid past a later compromise.
5. **Independent creation** (someone genuinely reinvents it later) →
   **not defeatable, by design.** You prove *you had it at T*, never that they
   copied. Priority ≠ exclusivity.

"Maximum integrity" = defeating the system requires breaking **all four**
primitives at once (forge Ed25519 **and** rewrite a hash chain **and** back-date
Bitcoin/TSA). Each is independently infeasible.

---

## 3. The layers

- **WHAT — content fixation.** `canonical.py`. Two distinct, domain-separated
  digests: **`raw_digest`** fixes the *exact bytes* (the authorship binding — the
  thing that gets timestamped) and **`content_digest`** fixes the *canonical*
  form (NFC unicode, normalized newlines, sorted-key JSON — for matching/dedup).
  Input classes are tagged so a string can never collide with its bytes or with a
  structure whose JSON it equals; non-portable values (NaN/Infinity, non-
  serializable types) are rejected, not silently hashed; and `fingerprint` binds
  several algorithms at once so a future hash break cannot be exploited by
  dropping the strong one. Always computed from content, never trusted from the
  caller; the digest can be timestamped without revealing the work.
- **WHO — non-repudiation.** Replace the demo HMAC (a *shared secret* = tamper
  evidence only) with **Ed25519**: sign with a private key only you hold; anyone
  verifies with your public key. Bind `originator` + `created_on` + the content
  digest into the signed payload, so forging your authorship is detectable. Keep
  the private key in **hardware**; record key-id + validity windows so rotation
  does not invalidate correctly-signed history.
- **UNCHANGED — append-only ledger.** A separate, immutable, hash-chained
  ledger of attestations: each entry `{payload, signature, prev_hash, hash}`,
  written once, never edited. The mutable gate-*verdict* stays a derived
  projection (see §5). Git itself is already a signed Merkle DAG — `git commit
  -S` + a public remote gives WHO + UNCHANGED + an independent WHEN for free.
- **WHEN — external anchoring.** Anchor the ledger head hash to **OpenTimestamps
  (Bitcoin)** and/or an **RFC-3161 TSA**. Bitcoin's proof-of-work makes "existed
  before block N" effectively impossible to back-date, with no one's permission.

---

> Front door: `authorship.Authorship` composes the whole stack — `register_concept`
> / `register_construction` → `prove` / `verify` → `manifest` / `manifest_text`
> (a plain-language, affidavit-style record fixed by one Merkle root) — so a
> caller uses the authorship layer as one cohesive flow.

## 3a. Two roles — originator (source) vs constructor (builder)

Creation has two roles the ledger records but never conflates (`ledger.py`):

- **`originator`** — the human SOURCE of the original knowledge. This is the
  protectable intellectual contribution.
- **`constructor`** — the agent that BUILT the work from it (a person, or an AI
  assistant). This is a *provenance fact* — "who built it" — **not** a claim of
  ownership.

The distinction is load-bearing for honesty: **an AI cannot own or author IP**
(it is not a legal person, and purely machine-generated expression generally
isn't copyrightable). So a machine-built work is recorded as *constructed by* the
tool, while its **originator flows through and remains the sole locus of
protection**. Attributing construction to the tool transfers nothing to it — it
just documents how the work was made, which makes your originating contribution
the clear, unambiguous IP.

The "mirror": a **concept** attestation (`kind="concept"`, originator = you) is
the source; a **construction** attestation (`kind="construction"`, constructor =
the builder) carries `derived_from` lineage back to it. So every built artifact
reflects back to its human source — `concept_roots()` / `attributed_source()`
trace any construction, through any chain of further constructions, to the
originator it descends from, and the whole mirror is tamper-evident in the
append-only ledger. What the system asserts is *"built by X, sourced from you"*;
what it protects is *you as the source*.

For **co-authored** works the model generalises beyond a single originator:
`register_contribution` records each contributor's claim (their identity, `role`,
and claimed contribution over the shared work) as its own chained, tamper-evident
attestation, and `contributors(work_id)` lists them - so joint authorship is
provable and a contribution dispute has an ordered, signed record.

---

## 4. The output that makes it "ultimate": portable proof bundles

The deliverable is not a database row but a **self-contained proof** anyone can
verify with standard open tools, *without trusting this software*. **Built**
(`merkle.py`, `proof.py`): `build_proof(ledger, record_id)` emits a plain-JSON
bundle and `verify_proof(bundle)` re-derives every claim from the bundle alone.

```
{ version, attestation {record_id, kind, raw_digest, originator,
                        constructor, derived_from, created_on, signature, ...},
  merkle_root,                 # the single value to anchor externally (WHEN)
  inclusion_proof,             # audit path: the work is one entry under the root
  ledger_head, attributed_source }
```

`verify_proof` (the reference implementation + executable spec) checks, with
nothing but the bundle: (1) the attestation's recorded `entry_hash` matches a
recomputation over its own who/what/when fields - so editing the originator,
content digest, or date is caught; and (2) the **Merkle inclusion proof**
reconstructs the stated root - so the work provably is one of the entries
committed under it (one anchor proves many works, each with a compact path). The
author **signature** is verified only when a verifier (the author's public key)
is supplied - integrity + inclusion is the verdict on its own, and a signature is
never assumed valid.

Verification independence is the line between "a thing I assert" and "a thing
the universe can check." Anchoring the root externally (the WHEN phase) and
plugging Ed25519 into the verifier complete the chain; both slot into this
bundle without changing its shape.

---

## 4a. Automating the anchor — and how "automatic" actually travels

`anchor.py` makes anchoring automatic *when the code runs*: `Authorship.anchor()`
writes the manifest, **git-commits** it (optionally `-S` signed), and submits its
hash to **OpenTimestamps** (Bitcoin). Every step is best-effort and **honest** -
if git, the `ots` client, or the network is missing, that step is reported
*skipped*, never silently assumed done.

The important correction: **"automatic" cannot live in an AI's memory.** A
different Claude session has no memory of this one and no built-in behaviour - it
only does what the code it runs tells it to. So the automation lives in things
that **travel with the work**, and whatever executes them (you, CI, or a Claude
session running the code) anchors *because the code says to* - which is the more
reliable design, since it works with no AI in the loop at all. Three ways to wire
it, increasingly hands-off:

1. **In code** — call `Authorship.anchor()` at the end of a session. Portable;
   runs wherever the code runs.
2. **Git hook** — `hooks/post-commit` OpenTimestamps-stamps the manifest after
   every commit. Enable with `git config core.hooksPath hooks` (needs
   `pip install opentimestamps-client`). It only *stamps* (never commits), so it
   cannot recurse.
3. **CI** — `.github/workflows/anchor.yml` runs the anchor server-side, with no
   local tools needed. It fires only when `authorship_ledger.json` changes,
   regenerates the manifest, OpenTimestamps-stamps it, and commits the manifest +
   proof back (loop-safe: the commit-back never touches the ledger path).
4. **Claude Code web SessionStart hook** — `.claude/hooks/session-start.sh`
   (registered in `.claude/settings.json`) auto-anchors when a *web* session
   starts, best-effort, never failing the session. This is mechanism #1 fired on
   session start - still the **repo** carrying the behaviour, not an assistant
   remembering.

---

## 5. How it maps onto the existing system (integration seams)

From the readiness audit — the foundation is well-shaped:

- **Signing seam (clean).** `verify_signature(block, entry) -> bool|None` is
  injected through `gate_provenance` → `gate_batch` → `resweep` →
  `quarantine.backfill`; `default_verify_signature` dispatches on
  `authenticity_scheme`. Adding an `"ed25519"` branch is purely additive.
  *To close:* thread the verifier through `run_pipeline`; stop `derive_provenance`
  from minting its own signature (the **author** signs, not the pipeline).
- **Schema.** Add `originator` + `created_on` to `BOUND_FIELDS` (a signature
  **version bump** — old signatures stop verifying by design) and update fixtures.
- **Store → ledger.** `ProvenanceStore` is a mutable dict (overwrite on re-add,
  in-place verdict edits in `resweep`). Do **not** immutabilize verdicts; add a
  *separate* append-only attestation ledger and keep the verdict a derived view.
- **Registry.** Public keys live in a dedicated **author-key registry** (never
  co-located with signing secrets); the trusted-source registry gains an author
  identity → public-key binding.
- **Content hash.** Compute `integrity_digest` via `canonical.content_digest` at
  ingest and in `derive_provenance` — never inside the pure gate (it has no
  content).
- **Dependency.** Ed25519 needs `cryptography` (or PyNaCl) added to
  `requirements.txt` / `pyproject.toml`; manylinux wheels keep the 3.10–3.12 CI
  matrix green.

---

## 6. Build plan (strongest-first, phased)

1. **Foundation** *(done)* — content canonicalization + hashing (`canonical.py`,
   hardened: exact `raw_digest` vs canonical, domain separation, bound multi-
   hash); proprietary `LICENSE` + `NOTICE`; this design doc.
2. **Authorship** *(done)* — the two-role mirror (`ledger.attest_concept` /
   `attest_construction`, originator vs constructor) plus **Ed25519 signing**
   (`signing.py`): a signer binds the full authorship claim (record_id, kind,
   raw_digest, originator, constructor, derived_from, role, created_on) and an
   author-key registry verifier plugs into `verify_proof`. Opt-in: only
   `signing.py` imports `cryptography`, so the rest of the package works without
   it. (The earlier sandbox block was a broken `cffi`, not the algorithm.)
3. **Immutability** *(done)* — append-only hash-chained `AttestationLedger`
   (`verify()` detects edits/reorders), separate from the mutable verdict.
4. **Anchoring** — Merkle aggregation + portable proof bundle + standalone
   verifier are **done** (`merkle.py`, `proof.py`); the **auto-anchor driver is
   done** (`anchor.py` / `Authorship.anchor()` — git commit + OpenTimestamps,
   best-effort with honest skips, plus a `hooks/post-commit`); only the actual
   `ots` execution is *pending* (needs the client + network, not present in this
   sandbox).
5. **Legal track (owner action, outside code)** — register copyright on
   important works; trademark the *name*; use defensive publication for original
   methods; sign git commits (`git commit -S`).

### Expanded scope (from design review — for maximum protection)

Beyond the four phases, a review of "what actually survives a key leak, a dead
timestamp authority, or a courtroom" surfaced these, highest-leverage first:

1. *(done)* **A portable proof-bundle format + a standalone verifier** that re-derives
   every claim from raw bytes with standard tools (`ots verify`, `openssl ts`,
   `git`) — "verifiable without trusting this software" is only true once this
   verifier exists. The single highest-value deliverable; it is also the
   executable spec for the bundle.
2. *(done — `signing.py`)* **Bind the authorship metadata into the signature.**
   `originator`, `created_on` (and the rest of the claim) are in the signed
   payload, so the verifier rejects any displayed claim not covered by the
   signature. (A per-attestation nonce to further harden against replay remains a
   possible refinement.)
3. **Multi-anchor WHEN with a survivability model.** Require ≥2 independent
   anchors; define WHEN as the earliest time provable from *any surviving* one,
   so losing a source degrades precision but never voids the claim.
4. **Sign-time signature timestamping (the "2030 problem").** Anchor
   `H(content ‖ signature ‖ key-id ‖ created_on)` *at signing*; a signature is
   valid iff anchored *before* the key's revocation timestamp (LTV semantics).
5. *(done)* **Merkle aggregation** — batch works into a tree, anchor only the root, ship a
   per-work inclusion proof; scales anchoring and hides publication cadence.
6. **Key management** — an author-key registry (key-id, validity window, status,
   revocation timestamp), a written generation/rotation ceremony, and optional
   **M-of-N** custody so no single device compromise can impersonate you.
7. *(done — `monitor.py`)* **Reverse-P2 infringement monitoring** — treat your protected works as the
   corpus and scan external text for high-containment matches, with the proof
   bundle as ready-made evidence (finds copies; never *proves* copying).
8. *(done — `authorship.py`)* **Legal-evidence packaging** — a human-readable authorship manifest plus a
   single repo-state root hash, so one anchor fixes the whole corpus at a date.
9. **Defensive-publication automation + a private original-concepts registry**
   (concept digest → earliest anchor date) to establish prior art and precedence
   even for unpublished ideas. *(The private concept-registry / commit-by-hash is
   done — `Authorship.register_concept(digest=...)` records a concept by its hash
   without disclosing the content, and `reveal_matches` proves a later reveal is
   the committed one: the "sealed envelope done right". Automated public
   disclosure to a durable venue remains an owner action.)*

> Sandbox note (resolved): the earlier Ed25519 block was a broken `cffi`
> install, not the algorithm or the network — reinstalling it made Ed25519 (and
> OpenTimestamps' `ots` client) work, so **WHO and the anchor are now built and
> tested here**. What genuinely remains is external timestamp *execution* (an
> `ots` stamp needs the calendar servers, which a CI/web run reaches) and the
> owner-only legal actions.

---

## 7. The hard limits — stated plainly

1. **Priority ≠ exclusivity.** You can prove *you* had it at T; never that
   another person copied rather than independently created. Honest by design.
2. **Ideas are not ownable** — only your *expression* and its precedence. No
   system, legal or cryptographic, restricts use of a concept itself.
3. **First *relative to evidence*, not first in the universe.** An earlier valid
   anchor by someone else is earlier; the system is symmetric.
4. **Custody is the soft underbelly.** A leaked private key breaks authorship;
   hardware custody + timestamped signatures are the defense.
5. **Crypto produces evidence, not judgment.** It makes facts unforgeable;
   people and courts still decide meaning — the same discipline as the rest of
   this project: gate the checkable, attest the provable, reserve judgment for
   humans.
6. **Not a substitute for copyright registration** if you need to litigate; it
   is the contemporaneous evidence that makes registration and enforcement
   credible.

---

## The through-line

> The pipeline already refuses to assume legitimacy, originality, or rights.
> This layer refuses to assume authorship too — it makes "this was mine, exactly
> this, as of this date" a fact a stranger can verify and a forger cannot fake,
> while staying honest that precedence is not a monopoly on the idea.
