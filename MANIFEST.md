# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T22:12:30.606663+00:00`
- records: **4**
- chain head hash: `385803b0670914fd237973002b062230f6018262e96f970800162b46e633a937`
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
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T22:12:29.612852+00:00 | `e4c5659553f9...` | — | 0.00/2 | `git:c52a567cc77d9d7c978925e20cf0a304a8d905a4` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T22:12:29.944386+00:00 | `2d0c215a8a97...` | — | 0.00/0 | `git:c52a567cc77d9d7c978925e20cf0a304a8d905a4` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T22:12:30.066524+00:00 | `463c407aef8e...` | — | 0.00/0 | `git:c52a567cc77d9d7c978925e20cf0a304a8d905a4` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T22:12:30.534186+00:00 | `d7e3a7157d38...` | — | 0.00/0 | `git:c52a567cc77d9d7c978925e20cf0a304a8d905a4` |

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
