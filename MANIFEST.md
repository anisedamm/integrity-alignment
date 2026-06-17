# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-17T03:33:08.997323+00:00`
- records: **5**
- chain head hash: `de71f83a36ebc1db98b7314140aed961babccffffb8dbbcd30a4f7d75276cf84`
- chain status: **intact**
- signatures: **1/5** valid
- standing: **all active**
- corpus coherence: **0.80** (4/5 in one web; 2 component(s)); islands: ['information-readme']
- information types: data×1, text×4
- streams: human×3, mirror×0, collaboration×2 (parallelism 1.00)
- signing public key(s) — verify against these:
  - `8d3d3db06f9e38fe611a7682b51724f316941d0e949afa9c0f77219589a10ff3`

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | align | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|-------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T22:22:19.921413+00:00 | `e4c5659553f9...` | — | 0.00/3 | `git:1539cef0be8339a5a3038816584b4e4f27e64623` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T22:22:20.334306+00:00 | `b205d89c0dfe...` | — | 0.00/0 | `git:1539cef0be8339a5a3038816584b4e4f27e64623` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T22:22:20.499172+00:00 | `463c407aef8e...` | — | 0.00/0 | `git:1539cef0be8339a5a3038816584b4e4f27e64623` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T22:22:21.016082+00:00 | `ffe4f0686a11...` | — | 0.00/0 | `git:1539cef0be8339a5a3038816584b4e4f27e64623` |
| 4 | `concept-units` | Concept units of elementary algebra | anise.damm | author | data | — | 2026-06-17T03:33:08.900041+00:00 | `90fe729b6fea...` | ✓ | 0.00/0 | `git:941d0eaf0f95fe1cfe08d478bc07279768d5cbf7` |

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
