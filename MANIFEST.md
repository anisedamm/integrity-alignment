# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T14:45:21.329540+00:00`
- records: **4**
- chain head hash: `4329b08c6913d3aca7c29a01511227d72fedc5f75047fb2acbc17cf7ae303879`
- chain status: **intact**
- signatures: **0/4** valid
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T14:45:20.871807+00:00 | `e4c5659553f9...` | — | `git:1e55db4596ce50b4a970c65e5a4e30565e87a149` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T14:45:21.018215+00:00 | `9c0533136f6a...` | — | `git:1e55db4596ce50b4a970c65e5a4e30565e87a149` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T14:45:21.120466+00:00 | `463c407aef8e...` | — | `git:1e55db4596ce50b4a970c65e5a4e30565e87a149` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T14:45:21.262846+00:00 | `f738a351dd6b...` | — | `git:1e55db4596ce50b4a970c65e5a4e30565e87a149` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
