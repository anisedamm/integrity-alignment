# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T14:48:22.840174+00:00`
- records: **4**
- chain head hash: `4d864fffbb33cfe30f3511bfb56b1c0a1fc25a78b9d8bebcdeb9839ad806fd92`
- chain status: **intact**
- signatures: **0/4** valid
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T14:48:22.298200+00:00 | `e4c5659553f9...` | — | `git:6d391443a3de8458a52f9397fcb173b6306a499e` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T14:48:22.519689+00:00 | `9c0533136f6a...` | — | `git:6d391443a3de8458a52f9397fcb173b6306a499e` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T14:48:22.627754+00:00 | `463c407aef8e...` | — | `git:6d391443a3de8458a52f9397fcb173b6306a499e` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T14:48:22.777624+00:00 | `dc02ab6dcaf4...` | — | `git:6d391443a3de8458a52f9397fcb173b6306a499e` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
