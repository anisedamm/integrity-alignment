# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T14:20:00.333639+00:00`
- records: **4**
- chain head hash: `ca9b9748d06a6da38cea3b6281bd48f3a1037c93ceab94a133d9c2713a047676`
- chain status: **intact**
- signatures: **0/4** valid
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | 2026-06-16T14:19:59.925056+00:00 | `a777548f0bab...` | — | `git:016123cc263ee1dd686f449947036e890eab75bf` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | 2026-06-16T14:20:00.056989+00:00 | `c18db1536e38...` | — | `git:016123cc263ee1dd686f449947036e890eab75bf` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | 2026-06-16T14:20:00.153610+00:00 | `463c407aef8e...` | — | `git:016123cc263ee1dd686f449947036e890eab75bf` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | 2026-06-16T14:20:00.277207+00:00 | `b71757bfa95b...` | — | `git:016123cc263ee1dd686f449947036e890eab75bf` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
