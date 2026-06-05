# P1 — decision record

> Status: **decisions, implemented** (p1_provenance.py / rights.py / quarantine.py). Resolves the open questions in
> [`p1-provenance-gate.md`](p1-provenance-gate.md) §9. Each entry states a
> decision, the reasoning, and any sub-question still genuinely open, so design
> can proceed without re-litigating settled ground.

---

## D1 — `authorization_ref` / `consent_ref` are validated by call-out, not inline

**Decision.** P1 does not itself judge whether an authorization or consent is
valid. It gates on *resolution*: the reference must resolve in an external
rights/consent system and come back **active**. P1 stores the answer and the
time it was checked.

**Why.** Validity of a contract or a consent is a moving, authoritative fact
owned elsewhere; baking the logic into P1 would duplicate (and drift from) the
system of record. P1's honest claim shrinks to the checkable one: *"a live,
resolvable authorization exists"* — not *"this authorization is legally sound."*

**Resolver contract.** `resolve(ref) -> {status: active|revoked|expired|unknown,
checked_at}`. `active` → the check passes; anything else → BLOCKED (for an
expired/revoked right) or UNVERIFIABLE (for `unknown`, i.e. the resolver itself
could not answer — absence of an answer is not innocence).

**Still open.** Caching policy for resolver answers (a revocation must
invalidate a cached `active` quickly); resolver outage handling (fail to
UNVERIFIABLE, never to PASS).

---

## D2 — authenticity scheme is per-source, declared in the registry

**Decision.** No single global scheme. Each trusted-source entry declares its
`authenticity_scheme`: **signature with a public key** for external sources
(strongest, non-repudiable), **HMAC with a key id** for internal/partner feeds,
and **plain digest** only where the goal is corruption-detection, *not*
authenticity (and the registry marks that source as authenticity-unverified).

**Why.** Sources differ in what they can offer; forcing one scheme would either
exclude real sources or overstate the guarantee for weak ones. Declaring it
per-source keeps the strength of the claim honest and visible.

**Key rotation.** The `integrity_digest` carries a key id; the registry holds
the current key plus a bounded set of previous keys with validity windows, so
rotation does not retroactively invalidate correctly-signed historical records.

**Still open.** Key distribution/rotation operational ownership; whether
plain-digest sources are admissible at all for `restricted`/`private` content
(leaning: no).

---

## D3 — the trusted-source registry has a named owner and a two-person rule for non-public sources

**Decision.** A **data-governance owner** role maintains the registry. Adding or
revoking any source requires attribution (`set_by`, `set_on`) and a
`review_due`. **Adding a `restricted` or `private` source requires two
distinct approvers** (a two-person rule); adding a `public` source requires one.

**Why.** The registry is the root of trust for the whole of R2 — if it can be
edited casually, every downstream PASS is hollow. The two-person rule is
proportionate to the higher stakes of admitting non-public data, where the cost
of a wrong entry is a rights violation, not just bad data.

**Audit.** Registry changes are themselves rights-relevant events and feed P3:
"trusted source implies rights" is only as good as the discipline behind
entries, so the entries are audited like any other proxy.

**Still open.** Exact approver roles/identities (org-specific); review cadence
per access class (proposed: `private` shortest, `public` longest).

---

## D4 — derived records use most-restrictive-wins; `chain` records the merge

**Decision.** Confirmed. A record derived from multiple inputs inherits:
the **strictest** `access_class` among inputs, the **intersection** of permitted
uses/licenses, `requires_consent = any(inputs)`, and is **BLOCKED if any input
would block**. The `chain` field records every contributing `source_id` and the
transform applied.

**Why.** Rights do not dilute by mixing. The conservative rule is the only one
that cannot be used to launder a tainted input clean by averaging it with clean
ones — which is the precise failure mode this guards against.

**Merge semantics.** `chain` is the union of inputs' chains plus this step;
provenance is never dropped on aggregation, so a later takedown can be traced
back to the exact contributing input (this is what makes P3's blame-attribution
possible at all).

**Re-classification is bounded, not open.** A review flagged that "a human may
re-bless a transformed derivation as less-restricted" reopens the exact
laundering path D4 closes. So the exception is **off by default**, and if ever
enabled it must be: **logged**, **two-person**, and **non-transitive** — a
re-blessed record may not itself become a clean *input* to further derivation
(or mixing→transforming→re-blessing becomes a laundering loop with a sign-off).

**Still open.** Representation of partial/weighted derivations (e.g. a record
mostly from one source).

---

## D5 — UNVERIFIABLE/BLOCKED records go to a quarantine store with an adjudication queue

**Decision.** Non-passing records are **not dropped and not passed** — they are
written to a quarantine store carrying the outcome and the disqualifying
reasons, and enter a human **adjudication queue** owned by a data steward.
Resolution is one of: provenance **backfilled** (then re-gated), **purged**, or
**escalated**. Nothing leaves quarantine silently.

**Why.** This is the operational home of "absence of provenance is not
innocence." Without an explicit quarantine + queue, UNVERIFIABLE would collapse
in practice into either silent drop (losing recoverable data) or silent pass
(the false green). The queue forces the judgment to be made by a person and
recorded.

**Still open.** SLA for adjudication (stale quarantine is its own risk —
arguably a `reviews_overdue`-style enforcement on the queue); retention policy
for purged records' provenance stubs (keep the stub for audit, drop the
content).

---

## The through-line

> Every decision here pushes the same way: where P1 cannot itself know a fact
> (is this authorization valid? is this source really trustworthy? is this
> derived record clean?), it **defers to an accountable owner and records the
> deferral** — rather than guessing, and rather than letting the unknown pass as
> fine. The gate's job is not to be the authority on rights; it is to refuse to
> proceed without one.
