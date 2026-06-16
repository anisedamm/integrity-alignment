# Thought flow — why this pipeline exists

This document captures the reasoning that produced the three-layer design, so
the *why* travels with the code. It is the context behind the rules in the
README, in the order the ideas actually arrived.

## 1. A status check is not a verdict on truth

We started from a plain question — what is a commit status? It is a label
pinned to a commit: `pass` / `fail` / `pending`, plus a context and a link.
A **check** is the same idea at higher resolution (annotations, output,
re-runs). Neither is GitHub's own opinion. Both only ever report:

> "A tool someone configured ran against this commit, and its verdict was X."

So a green status means **"nothing I was told to check objected"** — not
"this is correct."

## 2. A status is a proxy for correctness

Because the verdict only reflects the checks that exist, it is a **proxy**.
Optimising to make the proxy green is not the same as being correct — that is
Goodhart's law / reward hacking. The right stance toward a green check is
mild suspicion, not trust.

## 3. A threshold is an authored, calibrated construct

Most checks encode a **threshold** (coverage ≥ 80%, errors = 0). That line is:

- **authored** — a human chose it; it is not innate to the data, and
- **calibrated** — set at what the system can plausibly achieve, not at the
  pure ideal (nobody requires 100% coverage).

So an integrity threshold is a **constructed compromise between an ideal of
correctness and a reality of capability**. "True" never sits at the line;
the line is the livable approximation of it.

## 4. The gap the gate leaves open

A gate *judges* but does not *understand*, and nothing *distrusts the gate*.
That gap is the whole design:

| Layer | Role | What it fixes |
|-------|------|---------------|
| **L1 Integrity** | pass/fail gate | the verdict itself |
| **L2 Observation** | describe, never judge | the gate cannot *understand* the data |
| **L3 Alignment** | watch proxy vs. target | nothing otherwise *distrusts* the gate |

L2 adds the understanding a gate lacks. L3 treats every threshold as a proxy
and back-tests whether it still tracks its true objective.

## 5. The lesson we then lived

The pipeline's first CI run failed with a false green of exactly the kind L3
is built to catch. Locally `python -m pytest` passed — but `-m` silently put
the repo root on `sys.path`, so the import worked. CI's bare `pytest` does
not, so the package was invisible and collection failed before any test ran.

**The local green measured a different condition than the real target.** That
is Goodhart in miniature: a passing proxy that did not mean what we assumed.
The fix was not to re-run the proxy that lied, but to verify against the
*actual* CI condition (running from outside the repo root) and to make the
import robust via `pyproject.toml`.

## 6. Three gaps the first cut left open — and closing them

The first alignment layer applied its discipline to *other people's* thresholds
but quietly exempted three of its own. Each gap is the same failure the layer
exists to catch, so each fix is the layer turned on itself.

1. **The auditor's own thresholds were buried.** `min_correlation`,
   `max_green_target_gap`, `min_history` were module constants — "an
   unattributed threshold is a liability", committed by the code built to
   prevent it. They now live in the registry's `audit_config` block, attributed
   and review-bound (`AuditConfig.from_registry`). This does not make the auditor
   self-auditing — nothing audits the auditor — it stops the *regress* from
   hiding. The proxy regress bottoms out in human judgement, in the open.
2. **The objective was stipulated, not measured.** L3 back-tested against a
   `true_metric` a caller typed in — another assertion. `objective.py` now
   *computes* the realised objective (recall from labels + scores), so L3 judges
   a measured value. Declared alignment → verified alignment. And the audit is
   direction-aware: a lower-is-better objective (calibration error) is judged
   correctly rather than inverted.
3. **`review_due` was inert.** Every threshold named a review date nothing read;
   a lapsed review is its own false green. `governance.reviews_overdue` turns
   each date into a gate, so CI goes red the day a line stops being re-justified.

## 7. The alignment *is* integrity — and authorship is the same shape

The objective these proxies stand for is not an arbitrary metric: it is
**integrity**. Informational integrity (the data is what it claims to be) and
intellectual integrity (its provenance and authorship hold) are the target the
green gate is only ever a proxy for. That is why the authorship framework is not
a separate concern bolted on — it is L3's objective made first-class. So the
authorship thresholds (recognition, restatement) are registered in the same
registry (`authorship_audit_config`) and answer to the same review cadence: one
governance, two halves of one integrity.

A threshold is also *authored*, often by more than one person. The sensitive
lines — the auditor's own knobs, the recognition line a human and a mirror
co-wrote — carry a **two-person rule** (`requires_two_person`): if a rule rests
on a single signature, `governance.under_attributed` flags it. Authorship of the
rule itself must be real, not nominal — the multi-collaborator case of "never let
a verdict masquerade as understanding".

## The through-line

> A check is a proxy. A threshold is an authored approximation of "true",
> calibrated to capability. Trust the gate only as far as you keep watching
> the gap between it and the goal it stands for — and when a check goes green,
> confirm it measured the thing you actually care about.

The three design rules in the README fall directly out of this:

1. Never let a verdict masquerade as understanding (L1 vs L2 stay separate).
2. Every threshold carries its provenance (`proxy_registry.yaml`).
3. Continuously measure proxy drift from target (L3).
