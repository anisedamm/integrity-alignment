# Information

A three-layer **data/ML integrity pipeline with an alignment angle**.

The design separates two things that are usually collapsed: a *verdict* (does
this clear the line?) and *understanding* (what is this data, really?) - then
adds a third layer that refuses to trust the verdict on faith.

| Layer | Question it answers | Output | Blocks? |
|-------|--------------------|--------|---------|
| **L1 Integrity** | Does this clear the thresholds I set? | `pass` / `fail` + reasons | yes |
| **L2 Observation** | What *is* this data - shape, drift, where the surprises live? | a description, never a verdict | no |
| **L3 Alignment** | Does "green" still mean we hit the goal? | proxy-to-target gap (anti-Goodhart) | no |

The headline output is deliberately **not** "% green". It is L3's proxy-to-target
gap: the live answer to *"does pass/fail still mean what we think it means?"*

## Layout

```
integrity_pipeline/
  l1_integrity.py    # fast binary gates  (swap-in: pandera / great-expectations)
  l2_observation.py  # describe, don't judge (swap-in: evidently / whylogs)
  l3_alignment.py    # proxy registry audit  (anti-Goodhart back-test)
  objective.py       # compute the real metric a proxy stands for (verify, not stipulate)
  governance.py      # enforce review_due: a lapsed review fails the build
  pipeline.py        # compose L1 -> L2 -> L3
proxy_registry.yaml  # every threshold declared as a proxy, with provenance
                     # ...including L3's own audit thresholds (audit_config)
tests/test_pipeline.py
```

## Quickstart

```bash
pip install -r requirements.txt
pytest -v
```

```python
from integrity_pipeline import run_pipeline

report = run_pipeline(
    batch=current_df,
    reference=baseline_df,   # enables L2 observation
    history=outcomes_df,     # enables L3 alignment audit
)
print(report.headline)
```

## The three design rules

1. **Never let a verdict masquerade as understanding.** L1 says "passed", not
   "correct". L2 stays separate so there is always a *description* behind the flag.
2. **Every threshold carries its provenance — and it expires.** `proxy_registry.yaml`
   records who authored each line, the objective it approximates, and the capability
   it was calibrated against. This now includes **L3's own audit thresholds**
   (`audit_config`): the layer that distrusts thresholds no longer hides its own as
   buried constants. Provenance is enforced, not decorative — `governance.reviews_overdue`
   fails the build the day any `review_due` lapses, so a threshold must be re-justified
   or retired rather than silently trusted.
3. **Continuously measure proxy drift from target — against a *computed* objective.**
   The pipeline's most important output is not "green" but *"is green still tracking
   what we care about?"* L3's `true_metric` is no longer stipulated: `objective.py`
   computes it from ground truth (e.g. recall from labels + scores), so the audit
   *verifies* alignment instead of taking it on faith.

## Why three layers

> The full reasoning chain that produced this design — statuses → proxy →
> integrity threshold → the three layers → the false-green lesson — is captured
> in [`docs/thought-flow.md`](docs/thought-flow.md).


A pass/fail gate (think: a commit status) is an **authored, calibrated proxy** -
a creator's standard of "true", tempered by what the system can actually achieve.
It is blind to anything it was not told to assert, and a green proxy can sit on
top of a missed objective (Goodhart's law). L2 adds the *understanding* a gate
lacks; L3 treats the gates themselves with the suspicion a proxy deserves.

## Orchestration

`run_pipeline` has no orchestrator dependency, so it runs anywhere. The three
calls map one-to-one onto Prefect/Dagster tasks:

```python
@task
def l1(batch):            return gate(batch)          # may raise -> block run
@task
def l2(ref, batch):       return observe(ref, batch)  # never blocks
@task
def l3(history):          return audit_proxies("proxy_registry.yaml", history)
```
