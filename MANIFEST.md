# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T15:07:04.637900+00:00`
- records: **4**
- chain head hash: `b9451d5c16e90ad9704b5451b770df84cf4423087360cef9bb11068b2f1665ba`
- chain status: **intact**
- signatures: **0/4** valid
- standing: **all active**
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T15:07:04.159006+00:00 | `e4c5659553f9...` | — | `git:2416c62ab16902645cb2d5072d86a538494b0f47` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T15:07:04.316143+00:00 | `19e41e284074...` | — | `git:2416c62ab16902645cb2d5072d86a538494b0f47` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T15:07:04.418043+00:00 | `463c407aef8e...` | — | `git:2416c62ab16902645cb2d5072d86a538494b0f47` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T15:07:04.579956+00:00 | `bd7724453a27...` | — | `git:2416c62ab16902645cb2d5072d86a538494b0f47` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
