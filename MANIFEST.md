# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T17:17:48.808660+00:00`
- records: **4**
- chain head hash: `2ef178d04f050628fefd3c53e3c5866328056d121263e85efff3770e29bc6f0e`
- chain status: **intact**
- signatures: **0/4** valid
- standing: **all active**
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T17:17:48.188542+00:00 | `e4c5659553f9...` | — | `git:de591c74fbd699adcb3ed9ad1cdae116b000d94f` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T17:17:48.399408+00:00 | `dc1efefbd70e...` | — | `git:de591c74fbd699adcb3ed9ad1cdae116b000d94f` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T17:17:48.513157+00:00 | `463c407aef8e...` | — | `git:de591c74fbd699adcb3ed9ad1cdae116b000d94f` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T17:17:48.743952+00:00 | `5e38f37741f7...` | — | `git:de591c74fbd699adcb3ed9ad1cdae116b000d94f` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
