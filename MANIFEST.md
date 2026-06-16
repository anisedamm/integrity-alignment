# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T21:01:25.952363+00:00`
- records: **4**
- chain head hash: `f8ca24febad01de981bc4951343fca85131f5de5d01e6d5b4771505399cdb2f5`
- chain status: **intact**
- signatures: **0/4** valid
- standing: **all active**
- corpus coherence: **0.75** (3/4 in one web; 2 component(s)); islands: ['information-readme']
- information types: text×4
- streams: human×2, mirror×0, collaboration×2 (parallelism 1.00)
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | align | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|-------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T21:01:25.063849+00:00 | `e4c5659553f9...` | — | 0.00/2 | `git:d058874ad2c4fb08ce58b316e194f5ff914508ad` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T21:01:25.367050+00:00 | `2ee8ca8a1d89...` | — | 0.00/0 | `git:d058874ad2c4fb08ce58b316e194f5ff914508ad` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T21:01:25.485704+00:00 | `463c407aef8e...` | — | 0.00/0 | `git:d058874ad2c4fb08ce58b316e194f5ff914508ad` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T21:01:25.877930+00:00 | `defdbb21d52d...` | — | 0.00/0 | `git:d058874ad2c4fb08ce58b316e194f5ff914508ad` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.

`align` is `value/influence` — `value = purpose x truth` (descriptive,
corpus-coherence, not absolute truth) and `influence` is how many
downstream pieces build on it. Alignment accrues as distinct other authors
corroborate or derive from a piece; it is shown, never enforced.
