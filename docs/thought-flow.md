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

## 6. Closing the gaps the first cut left open

The first version stated the right rules but left three honest holes. Each fix
follows the same principle that produced the layers in the first place.

- **The auditor ran on un-audited thresholds.** L3's own knobs
  (`min_correlation`, `max_green_target_gap`, `min_history`) were buried
  constants — exactly the "unattributed threshold is a liability" failure the
  registry exists to prevent, committed by the layer built to prevent it. They
  now live in the registry's `audit_config`, attributed and review-bound. This
  does not make them *audited* — nothing audits the auditor — but it stops the
  regress from hiding. It bottoms out in human judgement, in the open.
- **Alignment was declared, not verified.** L3 audited against a `true_metric`
  that a caller typed in — itself just another assertion. `objective.py` now
  *computes* the realised objective (recall from labels + scores), so the audit
  judges a measured value. That is the verify-don't-stipulate move applied to
  the verifier's own input.
- **Provenance was recorded but inert.** Every threshold carried a `review_due`
  date that nothing enforced. A lapsed review is its own false green — a line
  no one questions but everyone trusts. `governance.reviews_overdue` turns the
  date into a gate: the suite (and CI) goes red the day a review expires.

## 7. Wiring the lessons into the run, and three more silent gaps

§6's fixes existed but sat off to the side; making them load-bearing exposed
more of the same failure - declarations nothing acts on.

- **The capabilities were orphaned.** `run_pipeline` ignored governance and the
  computed objective, so the headline could read "tracking their objectives"
  while a review had lapsed. The orchestrator now folds overdue reviews and
  audit coverage into the headline: a clean run is clean *for reasons you can
  see*, never by omission.
- **"No signal" was being read as "good".** L3 silently skipped any proxy with
  too little history. A proxy nobody has back-tested is a blind spot, not a
  pass, so audits now report `unaudited` proxies as a distinct coverage gap -
  the healthy-path test, which had only ever exercised one of three proxies,
  had to be widened the moment this was surfaced.
- **The registry could lie about the code.** Nothing checked that a proxy's
  recorded threshold still matched the value L1 enforces, or that every gate was
  registered. `registry_l1_mismatches` makes that drift a build failure - the
  registry is now answerable to the code it claims to mirror.
- **The objective was prose, and direction-blind.** The target lived only in a
  sentence (`recall >= 0.85`) and the audit assumed higher-is-better, which
  silently inverts a lower-is-better objective like calibration error. Targets
  are now a structured `target_value` + `target_direction`, declared once and
  read everywhere, and the alignment signal measures agreement between *passing*
  and *meeting the objective* - correct in both directions.

The pattern repeats at every level: a declaration is not an action. Each layer,
and now each fix, turns a thing that was merely *stated* into a thing that is
*checked*.

## The through-line

> A check is a proxy. A threshold is an authored approximation of "true",
> calibrated to capability. Trust the gate only as far as you keep watching
> the gap between it and the goal it stands for — and when a check goes green,
> confirm it measured the thing you actually care about.

The three design rules in the README fall directly out of this:

1. Never let a verdict masquerade as understanding (L1 vs L2 stay separate).
2. Every threshold carries its provenance (`proxy_registry.yaml`).
3. Continuously measure proxy drift from target (L3).
