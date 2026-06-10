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

## Provenance, rights & attribution (the P-layers)

The L-layers ask *is the data correct?* A parallel set of layers asks the
adjacent questions — *did we come by it rightfully, and do we attribute it
honestly?* — kept deliberately separate from integrity, and never a brake on the
development of new knowledge.

| Layer | Question it answers | Output | Blocks? |
|-------|--------------------|--------|---------|
| **P1 Provenance gate** | May we use this at all? (trusted source, license, live consent/authorization, authentic origin, in-jurisdiction) | `PASS` / `BLOCKED` / `UNVERIFIABLE` | yes |
| **P2 Originality** | Original, reference, or expanded — and is the overlap *acknowledged*? | a description + advisory hint | no |
| **P3 Rights audit** | Does "admitted" still mean we hold the rights? *(out-of-band)* | proxy-to-rights drift (lower-bound) | no |

Supporting machinery:

- **The spine** — a persistent provenance store keyed by `record_id`, plus
  `resweep`, which re-gates already-admitted records when trust changes: a
  revoked source or withdrawn consent propagates and **taints derivatives along
  their lineage**. Gating is not a one-shot.
- **Quarantine** — non-admitted records are neither dropped nor passed; they
  wait for human adjudication (backfill → re-gate / purge / escalate).
- **Information expansion** — `derive_provenance` lets new theories and
  frameworks build on cleared, attributed inputs; the result inherits its
  inputs' protection most-restrictive-wins (access, consent, authorization,
  license, jurisdiction) and earns its own. Integrity is a floor under
  knowledge, not a ceiling — see [`docs/information-expansion.md`](docs/information-expansion.md).

Three more design rules carry the originals into this half:

4. **Absence of provenance is not innocence** — missing/unverifiable provenance
   is quarantined, never a silent pass.
5. **Describe, never adjudicate** — P2 emits a similarity score, never a verdict
   of plagiarism; the human decides.
6. **You cannot strip protection by deriving** — obligations travel to a
   derivative; you may only *add* knowledge on top of cleared inputs.

The per-batch path is `run_pipeline(..., provenance=, store=, quarantine=,
use_jurisdiction=)`; the scheduled half is one call, `governance_sweep(store,
events=...)` (resweep + reviews across all three registries + rights audit +
adjudication backlog).

### Authorship — "this was mine first"

A parallel layer records and *proves* authorship of original work: content
hashing, Ed25519 signatures (non-repudiation), an append-only Merkle ledger,
portable proof bundles a stranger can verify offline, and automatic anchoring
(git commit + OpenTimestamps). One CLI documents and proves it:

```bash
python -m integrity_pipeline keygen                      # your Ed25519 keypair
python -m integrity_pipeline add --id finding-1 --originator anise.damm \
    --content-file finding-1.md --key-env AUTHOR_KEY     # register (signed)
python -m integrity_pipeline prove --id finding-1 --out finding-1.proof.json
python -m integrity_pipeline verify --bundle finding-1.proof.json \
    --author anise.damm=<public-key-hex>                 # VALID + signature
python -m integrity_pipeline anchor                      # commit + OpenTimestamps
```

See [`docs/using-authorship.md`](docs/using-authorship.md) (fresh-container
guide), [`docs/authorship-attestation.md`](docs/authorship-attestation.md)
(design), and [`docs/authorship-thought-flow.md`](docs/authorship-thought-flow.md)
(reasoning). It records authorship + *precedence of your expression* — honestly
not a monopoly on the idea.

## Layout

```
integrity_pipeline/
  # data integrity (R1)
  l1_integrity.py     # fast binary gates  (swap-in: pandera / great-expectations)
  l2_observation.py   # describe, don't judge (swap-in: evidently / whylogs)
  l3_alignment.py     # proxy registry audit  (anti-Goodhart back-test)
  objective.py        # compute the real metric a proxy stands for (verify, not stipulate)
  # provenance, rights & attribution (R2/R3)
  p1_provenance.py    # provenance gate: PASS / BLOCKED / UNVERIFIABLE (+ jurisdiction)
  provenance_store.py # the spine: persistent store + re-gating sweep + lineage taint
  rights.py           # D1 resolver: authorization/consent -> live status
  p2_originality.py   # similarity / acknowledgement (describe, never judge)
  p3_rights_audit.py  # rights-alignment audit (out-of-band, lower-bound)
  quarantine.py       # hold + adjudicate non-admitted records
  expansion.py        # derive new knowledge on cleared inputs (licenses.py lattice)
  provenance_config.py# registered P2/P3 thresholds
  # shared
  governance.py       # enforce review_due across all three registries
  pipeline.py         # per-batch: P1 -> L1 -> L2 -> L3
  governance_sweep.py # out-of-band: resweep + reviews + rights audit
proxy_registry.yaml        # L1 + L3 + P2/P3 thresholds, declared as proxies
trusted_source_registry.yaml  # the allow-list P1 checks against
rights_registry.yaml          # authorization/consent grants the D1 resolver reads
tests/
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
# PASSED L1, but 1 proxy(ies) never back-tested: ['dup_rate_lt_1pct']

report.alignment.alarms      # proxies drifting from their objective
report.alignment.unaudited   # proxies with too little history to judge (a blind spot)
report.overdue_reviews       # thresholds past their review_due date
```

The headline never just says "green": once L1 passes it spells out drift,
audit-coverage gaps, and lapsed reviews, so a clean run is clean for reasons
you can see.

To audit a proxy against a *computed* objective rather than a stipulated one,
build the history from ground truth (recall here) - the target is read from the
registry, declared once:

```python
from integrity_pipeline import build_alignment_history, audit_alignment

history = build_alignment_history(
    [(batch_df, proxy_passed), ...],   # one pair per past run
    proxy_id="null_rate_lt_2pct",      # target_value comes from the registry
)
result = audit_alignment("proxy_registry.yaml", history)
```

`registry_path` (default `"proxy_registry.yaml"`) resolves relative to the
working directory - pass an absolute path when running from elsewhere. A
missing registry makes `run_pipeline` skip the review check rather than fail
the run, but `audit_alignment` needs the registry and will raise if it is
absent.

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
