# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T19:19:08.238900+00:00`
- records: **4**
- chain head hash: `4e0c9ec4f78b1d13b200fb948113960c77ac222bd03908abaee22fd891403b1c`
- chain status: **intact**
- signatures: **0/4** valid
- standing: **all active**
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T19:19:07.457228+00:00 | `e4c5659553f9...` | — | `git:9d3558cede0136b55c759e2f1bccf6263cb065ff` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T19:19:07.743433+00:00 | `5aa3c2f8c262...` | — | `git:9d3558cede0136b55c759e2f1bccf6263cb065ff` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T19:19:07.869948+00:00 | `463c407aef8e...` | — | `git:9d3558cede0136b55c759e2f1bccf6263cb065ff` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T19:19:08.162187+00:00 | `d67db688b457...` | — | `git:9d3558cede0136b55c759e2f1bccf6263cb065ff` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
