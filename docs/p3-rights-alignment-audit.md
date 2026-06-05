# P3 — Rights-Alignment Audit (design spec)

> Status: **implemented** in `integrity_pipeline/p3_rights_audit.py`. The R2/R3
> analogue of L3, drilling down from [`information-integrity-spec.md`](information-integrity-spec.md)
> §4. Like L3, P3 **treats every provenance/originality signal as a proxy and
> watches its gap to the real human value.**

---

## 1. What P3 is for

P1 and P2 produce *proxies*. P3 distrusts them — it is where the system's
**alignment to the human values of IP, consent, and attribution** is actually
measured, rather than assumed. The question it keeps alive:

> Does a "clean" provenance gate and a "low similarity" score still *mean* we
> are respecting rights — or has green drifted from the thing it stands for?

This is the project's anti-Goodhart core, pointed at rights instead of data
quality.

---

## 2. The two proxy families it audits

| Proxy (goes green in P1/P2) | Stands for (the real objective) |
|------------------------------|----------------------------------|
| "license present / source trusted / authorized" | **we actually hold the right to use this** |
| "low / acknowledged similarity" | **no legitimate attribution or IP claim against this** |

Both are substitutions, and both can pass while the real objective is missed: a
license can be misapplied, a consent later revoked, a source's terms changed, a
paraphrase slip under the similarity line. P3's job is to catch that gap.

---

## 3. The ground truth — and the honest problem with it

L3 back-tests proxies against realised outcomes. P3's outcomes are **rights
events**:

- takedown / DMCA notices, complaints
- consent revocations
- license disputes or audit findings
- human-review verdicts on P2-flagged items
- legal outcomes

The honest difficulty, which the design must state loudly:

> **This ground truth is lagging, sparse, and survivorship-biased.** You learn a
> source was mis-licensed when a complaint arrives — possibly long after
> ingestion — and you only ever see the violations that *surfaced*. P3 can
> therefore only measure rights-alignment **retrospectively and incompletely.**
> A quiet quarter is weak evidence of compliance, not proof of it.

This is the opposite of L1's instant verdict, and pretending otherwise would be
its own false green.

---

## 4. The audit logic (mirroring L3)

For each rights proxy, over a window of records and the rights events attached
to them:

- **gap** = (rate the proxy passed) − (rate the objective was actually met,
  i.e. no rights problem materialised). A large positive gap means the gate
  says "fine" far more often than reality bears out — green-but-missing.
- **agreement** = does passing the proxy actually predict the absence of a
  rights event? (direction-aware, as in the L3 fix).

Alarm when the gap is too wide or agreement too weak: the proxy is drifting from
the value it stands for — *recalibrate the gate or retire the trusted source.*

Because the ground truth is slow (§3), P3's `min_history` and review cadence
must be **longer and more conservative** than L1's, and its silence must never
be read as a pass.

---

## 5. The rights-proxy registry

Every rights proxy is registered exactly like the data proxies in
`proxy_registry.yaml`:

| Field | Example |
|-------|---------|
| `id` | `trusted_source_implies_rights` |
| `stands_for` | "a trusted+authorized source means we hold usage rights" |
| `true_objective` | "rights-event rate ≤ baseline" |
| `target_value` / `target_direction` | `0.0` … (lower is better) `<=` |
| `set_by` / `review_due` | governance owner; conservative cadence |

So the audit's own thresholds, like L3's, are themselves attributed and
review-bound — the regress bottoms out in the open, as before.

---

## 6. Honest limits

- **Lagging truth** — P3 detects drift after it has already cost something; it
  reduces recurrence, it does not prevent first occurrence.
- **Survivorship → lower-bound only.** Only *surfaced* violations enter the
  ground truth, so P3's gap is a **lower-bound drift indicator**, never a
  compliance rate. `baseline` (the §5 target) must be a concrete *trailing
  surfaced-event rate per source*, not an absolute "true" rate the data cannot
  supply — and proactive sampling/audits are needed to counter the bias rather
  than waiting on inbound complaints. A low alarm rate is not a clean bill.
- **Attribution of blame is hard** — a takedown may implicate one source among
  many in a derived record; the composition `chain` (P1 §7) is what makes the
  audit traceable at all.
- **P3 measures alignment; it does not enforce law** — its alarms inform the
  humans accountable for rights decisions.

---

## The through-line

> P1 refuses to assume legitimacy; P2 refuses to assume originality; P3 refuses
> to assume that yesterday's "clean" still means clean today. It is the standing
> question — *does green still mean we are respecting rights?* — and its most
> honest output is not reassurance but a flag that a proxy we trusted has
> started to lie.
