# P1 — Provenance Gate (design spec)

> Status: **implemented** in `integrity_pipeline/p1_provenance.py`. Drill-down of the P1 layer
> sketched in [`information-integrity-spec.md`](information-integrity-spec.md)
> §4. P1 is the R2 (provenance & rights) analogue of L1: a fast, blocking gate.
> This document fixes its outcomes, its metadata schema, and the trusted-source
> registry it checks against. No code.

---

## 1. The defining decision: three outcomes, not two

L1 answers `pass` / `fail`. **P1 must answer three states**, because the whole
point of R2 is that *missing provenance is not innocence*:

| Outcome | Meaning | Disposition |
|---------|---------|-------------|
| **PASS** | Provenance present, source trusted & active, method permitted, license/consent satisfied, authenticity verified | proceed |
| **BLOCKED** | Affirmatively disallowed: untrusted/revoked source, disallowed acquisition method, private source without valid authorization, consent required but absent, or authenticity mismatch | reject |
| **UNVERIFIABLE** | Required provenance metadata missing or malformed — the question *cannot be answered* | quarantine, **never pass** |

`UNVERIFIABLE` is the load-bearing addition. A record with no license is not
"clean by default"; it is unproven, and unproven is not a pass. Collapsing
`UNVERIFIABLE` into `PASS` would reintroduce the exact false-green this project
exists to prevent — a green that means "I was told nothing," read as "all good."

---

## 2. Per-record provenance metadata

Every record must carry a provenance block. P1 does not infer these from
content (it cannot — see §6); they are **attached at ingestion and protected**.

| Field | Type | Purpose | Missing → |
|-------|------|---------|-----------|
| `record_id` | string | Stable identity that survives transforms; lets a later rights event (takedown, revocation) join back to this record, and a re-gating sweep find it | UNVERIFIABLE |
| `derived_from` | list | `record_id`s this was derived from — lineage for forward tracing and revocation propagation | — (optional) |
| `source_id` | string | Origin; must resolve in the trusted-source registry | UNVERIFIABLE |
| `provenance_signature` | string | The source's signature over the block (origin claims + content digest + `record_id`), making the *metadata* tamper-evident, not just the content | UNVERIFIABLE |
| `acquisition_method` | enum | How obtained: `licensed_api` \| `public_crawl` \| `partner_feed` \| `user_submitted` \| `purchased` \| `internal` | UNVERIFIABLE |
| `access_class` | enum | Source's declared access status: `public` \| `restricted` \| `private` | UNVERIFIABLE |
| `license` | string | SPDX-style id, `proprietary`, or `none` | UNVERIFIABLE |
| `authorization_ref` | string \| `n/a` | Proof of right to use a `restricted`/`private` source (contract/grant id) | conditional (see §5.4) |
| `consent_ref` | string \| `n/a` | Reference to a consent record, when personal data | conditional (see §5.6) |
| `acquired_at` | datetime | When obtained | UNVERIFIABLE |
| `integrity_digest` | string | Checksum/signature of content as received, for authenticity | UNVERIFIABLE |
| `chain` | list | Optional chain-of-custody: handlers/transforms applied since acquisition | — (optional) |

A provenance block that is *present but internally inconsistent* (e.g.
`access_class: private` with `authorization_ref: n/a`) is **BLOCKED**, not
`UNVERIFIABLE` — the contradiction is itself disqualifying information.

**Granularity.** Provenance attaches at the **source/batch** level and rows
inherit it; per-row resolver call-outs do not scale (a million-row batch would
mean a million external calls). Per-record provenance is reserved for records
that genuinely have independent origins. The `record_id` is still per-record so
identity and lineage survive even when the provenance block is shared.

**Re-gating, not one-shot.** Because the gate is a pure function of (provenance
+ current registry state), a scheduled **re-gating sweep** over the persistent
provenance store re-evaluates already-ingested records when trust changes — a
revoked source or withdrawn consent flips them from PASS toward BLOCKED on the
next sweep, not just at ingestion. Records embedded in a downstream artifact
additionally need that artifact's **taint policy** (retrain / quarantine /
logged residual-risk), which is out of P1's scope but depends on `derived_from`.

---

## 3. The trusted-source registry

The allow-list P1 checks against. It is **itself a proxy registry** — every
entry carries provenance and a review date, exactly like
`proxy_registry.yaml`, because "this source is trusted" is a proxy for "we
actually have the right to use what comes from it," and that can lapse.

| Field | Purpose |
|-------|---------|
| `id` | Matches a record's `source_id` |
| `name` | Human label |
| `access_class` | The source's true access status (`public`/`restricted`/`private`) — cross-checked against the record's claim |
| `permitted_methods` | Which `acquisition_method`s are allowed for this source |
| `permitted_licenses` | Licenses valid for content from this source |
| `requires_consent` | Whether records carry personal data needing consent |
| `authenticity_scheme` | How to verify `integrity_digest` (e.g. public key, HMAC key id, hash algorithm) |
| `status` | `active` \| `suspended` \| `revoked` — a revoked source BLOCKS even previously-accepted records |
| `set_by` / `set_on` / `review_due` | Provenance of the entry; a lapsed review is enforced exactly as in `governance.reviews_overdue` |

The registry's own thresholds and the trust decisions are governance: when a
source is `revoked` or its review lapses, that is not a silent change — it
flips records from PASS toward BLOCKED/UNVERIFIABLE on the next run.

---

## 4. Authenticity vs trust — two different checks

A subtle but essential split:

- **Trust** = "is this source on the allow-list, active, and used by a permitted
  method?" — a *registry lookup*.
- **Authenticity** = "is the content — *and the claim of where it came from* —
  actually what this source emitted, unaltered?" — a *cryptographic check* of
  `provenance_signature` over the block (origin claims + `integrity_digest` +
  `record_id`) against the source's `authenticity_scheme`. Signing only the
  content would prove "unaltered bytes" but not "from whom"; binding the origin
  claims into the signature is what makes a forged `source_id` detectable.

Both must pass. A trusted source with a **failing authenticity check** is
BLOCKED: the content claims an origin it cannot prove, which is the closest
mechanically-detectable signal to tampering or source-spoofing.

---

## 5. The gate checks (ordered; each maps to an outcome)

Run in order; the first disqualifying result wins, mirroring L1's
short-circuit on missing columns.

1. **Completeness** — all required provenance fields present & well-formed →
   else `UNVERIFIABLE`.
2. **Source resolves** — `source_id` exists in the registry and `status ==
   active` → else `BLOCKED` (unknown/revoked source).
3. **Method permitted** — `acquisition_method ∈ permitted_methods` → else
   `BLOCKED` (disallowed acquisition).
4. **Access-class rule** — record's `access_class` matches the registry's, and
   if `restricted`/`private`, `authorization_ref` is present and validates →
   else `BLOCKED` (unauthorized use of a non-public source). *This is the
   primary "private source used without permission" signal.*
5. **License** — `license ∈ permitted_licenses` and not `none` → else `BLOCKED`.
6. **Consent** — if `requires_consent`, `consent_ref` present and valid → else
   `BLOCKED`.
7. **Authenticity** — `integrity_digest` verifies under `authenticity_scheme`
   → else `BLOCKED` (content/source mismatch).

---

## 6. The "private/hacked" question, answered precisely

This directly addresses the motivating concern, and is honest about its edges.

**P1 CAN flag:**
- A record declaring a `private`/`restricted` source **without valid
  authorization** → BLOCKED (unauthorized access).
- A record whose content **fails authenticity** against its claimed source →
  BLOCKED (tamper/spoof signal).
- A source that has been **`revoked`** in the registry → BLOCKED.

**P1 CANNOT determine:**
- That data was *hacked* in the general sense. "Hacked" is a claim about how a
  third party obtained something; it is not a property of the bytes. P1 reduces
  it to the *detectable* proxy: **declared-private-without-authorization** or
  **authenticity failure**. A leak laundered through a plausible-looking public
  `source_id` with a valid-looking digest will pass — detecting *that* would
  require comparing against the private corpus itself, which by definition you
  usually do not (and should not) hold.

So P1's honest claim is narrow and true: *it gates unauthorized use of declared
non-public sources and content that cannot prove its origin* — not "it detects
theft."

---

## 7. The hard case: derived and aggregated records

A row computed from many sources has no single provenance. Before code, decide
the **composition rule**:

- **Most-restrictive-wins** (proposed default): a derived record inherits the
  strictest `access_class`, the intersection of permitted uses, and BLOCKS if
  *any* input would block. Conservative, and aligned with rights-protection.
- The `chain` field records the merge so the derivation is auditable.

This must be settled explicitly; silently dropping provenance during
aggregation is how rights-tainted data launders itself clean.

---

## 8. Contract with the existing pipeline

P1 sits *before* L1 (no point checking the integrity of data we have no right
to use). It returns a result shaped like `IntegrityResult` but with the
three-state outcome of §1, plus the disqualifying reasons — so the orchestrator
can treat `BLOCKED`/`UNVERIFIABLE` as hard stops and surface them in the
headline the same way L1 failures are surfaced today.

---

## 9. Open decisions remaining

1. **How `authorization_ref` and `consent_ref` are validated** — inline, or by
   call-out to an external rights/consent system (likely the latter; P1 then
   gates on "reference resolves and is active").
2. **Authenticity scheme(s)** — signatures vs HMAC vs plain digest, and key
   distribution/rotation.
3. **Registry ownership** — who may add/revoke a trusted source, and the review
   cadence (the entries are proxies and must be calibrated and review-bound).
4. **Composition rule** (§7) — confirm most-restrictive-wins, define the merge
   semantics for `chain`.
5. **Quarantine destination** — where `UNVERIFIABLE` records go and who
   adjudicates them (the human-review hook from the parent spec).

---

## The through-line

> P1 cannot tell you data was stolen. It can tell you the data *cannot prove it
> was rightfully obtained* — missing provenance, an unauthorized non-public
> source, a revoked origin, or content that fails to match its claimed source —
> and it refuses to let any of those pass as clean. That is the most an honest
> gate can promise: not a verdict on legitimacy, but a refusal to assume it.
