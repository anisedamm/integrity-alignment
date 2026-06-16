# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T14:39:36.658099+00:00`
- records: **4**
- chain head hash: `fd887461d2dc79c8f5e99c44a944c0fdaa5d73b0c850db6e743f4eef036c2a43`
- chain status: **intact**
- signatures: **0/4** valid
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | 2026-06-16T14:39:36.213927+00:00 | `e4c5659553f9...` | — | `git:8bd86f9f2a1dbaab8a193874ce6fc5592518638d` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | 2026-06-16T14:39:36.360911+00:00 | `d0c6f13b746c...` | — | `git:8bd86f9f2a1dbaab8a193874ce6fc5592518638d` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | 2026-06-16T14:39:36.471466+00:00 | `463c407aef8e...` | — | `git:8bd86f9f2a1dbaab8a193874ce6fc5592518638d` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | 2026-06-16T14:39:36.602445+00:00 | `52deac3c012a...` | — | `git:8bd86f9f2a1dbaab8a193874ce6fc5592518638d` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
