# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T20:49:17.246899+00:00`
- records: **4**
- chain head hash: `f7248224c3de1ca4567313ab5ad596f5b66e97338b148289a07f355c103e9e2e`
- chain status: **intact**
- signatures: **0/4** valid
- standing: **all active**
- corpus coherence: **0.75** (3/4 in one web; 2 component(s)); islands: ['information-readme']
- information types: text×4
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | align | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|-------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T20:49:16.357840+00:00 | `e4c5659553f9...` | — | 0.00/2 | `git:e7dba3f5f5fe5d09558c16318251e4a94fe228fe` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T20:49:16.655028+00:00 | `6c597501c9f3...` | — | 0.00/0 | `git:e7dba3f5f5fe5d09558c16318251e4a94fe228fe` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T20:49:16.777513+00:00 | `463c407aef8e...` | — | 0.00/0 | `git:e7dba3f5f5fe5d09558c16318251e4a94fe228fe` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T20:49:17.176868+00:00 | `eaaa772e5105...` | — | 0.00/0 | `git:e7dba3f5f5fe5d09558c16318251e4a94fe228fe` |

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
