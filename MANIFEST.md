# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T19:08:14.887224+00:00`
- records: **4**
- chain head hash: `7fa061e50546b5205195fda053e4777b5ccc630939048d141497209478cd2089`
- chain status: **intact**
- signatures: **0/4** valid
- standing: **all active**
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T19:08:14.153904+00:00 | `e4c5659553f9...` | — | `git:ad0cc5f81e8c366bf319d875d98cba03bd871671` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T19:08:14.410458+00:00 | `7cb2b3e0338b...` | — | `git:ad0cc5f81e8c366bf319d875d98cba03bd871671` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T19:08:14.537727+00:00 | `463c407aef8e...` | — | `git:ad0cc5f81e8c366bf319d875d98cba03bd871671` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T19:08:14.815464+00:00 | `5ce45481e06e...` | — | `git:ad0cc5f81e8c366bf319d875d98cba03bd871671` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
