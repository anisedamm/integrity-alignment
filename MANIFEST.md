# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T14:04:01.530141+00:00`
- records: **4**
- chain head hash: `f9d8c925df2e546b68cd6f6b9d21a0294a4656bde27a2983b956963cba1205b3`
- chain status: **intact**

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | recorded_at | content_hash | anchor |
|---|----|-------|-------|--------|------|-------------|--------------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | 2026-06-16T14:03:54.299606+00:00 | `a777548f0bab...` | `git:9b64383a771405daec04a008550e062d15391a49` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | 2026-06-16T14:03:54.403637+00:00 | `7339f48885b4...` | `git:9b64383a771405daec04a008550e062d15391a49` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | 2026-06-16T14:03:54.511533+00:00 | `463c407aef8e...` | `git:9b64383a771405daec04a008550e062d15391a49` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | 2026-06-16T14:03:54.619872+00:00 | `f81c3574fd15...` | `git:9b64383a771405daec04a008550e062d15391a49` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
