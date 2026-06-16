# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T22:22:21.105305+00:00`
- records: **4**
- chain head hash: `b9f9cca57aabcdf5703c3bf444037ccc83f58979450303d5857de90f5907aa78`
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
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T22:22:19.921413+00:00 | `e4c5659553f9...` | — | 0.00/2 | `git:1539cef0be8339a5a3038816584b4e4f27e64623` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T22:22:20.334306+00:00 | `b205d89c0dfe...` | — | 0.00/0 | `git:1539cef0be8339a5a3038816584b4e4f27e64623` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T22:22:20.499172+00:00 | `463c407aef8e...` | — | 0.00/0 | `git:1539cef0be8339a5a3038816584b4e4f27e64623` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T22:22:21.016082+00:00 | `ffe4f0686a11...` | — | 0.00/0 | `git:1539cef0be8339a5a3038816584b4e4f27e64623` |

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
