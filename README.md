# Information

A repository about one idea: **a check is a proxy, not a proof — so tell the
truth about the gap.** It carries two frameworks built on that spine:

1. A three-layer **data/ML integrity pipeline with an alignment angle**
   (`integrity_pipeline/`).
2. An **authorship & IP framework** that recognises a framework as sourced from
   an individual, and documents original authorship with tamper-evident
   timestamps (`authorship/`). See [Authorship & IP](#authorship--ip-framework).

## Data/ML integrity pipeline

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
  pipeline.py        # compose L1 -> L2 -> L3
proxy_registry.yaml  # every threshold declared as a proxy, with provenance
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
2. **Every threshold carries its provenance.** `proxy_registry.yaml` records who
   authored each line, the objective it approximates, and the capability it was
   calibrated against. An uncalibrated, unattributed threshold is a liability.
3. **Continuously measure proxy drift from target.** The pipeline's most important
   output is not "green" but *"is green still tracking what we care about?"*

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

## Authorship & IP framework

`authorship/` answers a different question with the *same* discipline: **whose
framework is this, and since when?** It splits the question into three signals
and refuses to let a weaker one borrow a stronger one's authority.

| Signal | Module | What it asks | What it proves |
|--------|--------|--------------|----------------|
| **Integrity** | `fingerprint.py` | has this been tampered with? | a content hash — exact, unforgeable |
| **Recognition** | `recognise.py` | does this derive from a registered work? | a similarity — a **proxy**, never proof |
| **Authorship** | `ledger.py` | who recorded it first? | a hash-chained timestamp — order, proof only as good as its anchor |

The recogniser is deliberately a **nearest-neighbour model over MinHash
fingerprints**, not a classifier that announces a winner. It reports three tiers
and keeps "proof" and "proxy" in different words:

- `VERBATIM` — content/normalised hash identical → proof of identity.
- `RECOGNISED` — similarity ≥ threshold → *a proxy for authorship, not proof*.
- `UNRECOGNISED` — nothing clears the (authored, calibrated) line.

```python
from authorship import Ledger, Recogniser

ledger = Ledger("authorship_ledger.jsonl")
ledger.register(                       # documents authorship + a UTC timestamp
    artifact_id="my-framework",
    author="anise.damm",
    title="My framework",
    text=open("framework.md").read(),
    external_anchor="git:<commit-sha>",  # anchor the time to a witness you don't control
)
assert ledger.verify().ok              # tamper-evident: any edit breaks the chain

result = Recogniser(ledger).recognise(open("suspect.md").read())
print(result.verdict)                  # VERBATIM / RECOGNISED (proxy) / UNRECOGNISED
```

Same idea from the command line (defaults to `authorship_ledger.jsonl`):

```bash
python -m authorship register framework.md --author "anise.damm" --title "My framework"
python -m authorship recognise suspect.md -v     # exit 0 if recognised, 1 if not
python -m authorship verify                       # prove the chain is intact
```

**On timestamps (read this).** The hash chain proves the *relative order and
immutability* of entries — you cannot backdate one without rewriting the whole
tail. It does **not**, alone, prove absolute wall-clock time; for that, anchor
the chain to a witness whose clock you do not control (commit the ledger to git,
or attach an RFC-3161 / OpenTimestamps token via `external_anchor`).
`created_claimed` is the author's unverified assertion; `recorded_at` is what
the chain attests. The full reasoning is in
[`docs/authorship-flow.md`](docs/authorship-flow.md).

The package is **pure standard library** — it adds no dependencies to the repo.
