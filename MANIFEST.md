# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T14:37:17.544570+00:00`
- records: **4**
- chain head hash: `9173cd8a6d39211c2161fe2b195f55be311aa0fedc6572882c5e3cb9068b8cf7`
- chain status: **intact**
- signatures: **0/4** valid
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | 2026-06-16T14:37:17.127067+00:00 | `e4c5659553f9...` | — | `git:4635ff72526a65220bf66cf5d8897304485b8d11` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | 2026-06-16T14:37:17.269084+00:00 | `d0c6f13b746c...` | — | `git:4635ff72526a65220bf66cf5d8897304485b8d11` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | 2026-06-16T14:37:17.366603+00:00 | `463c407aef8e...` | — | `git:4635ff72526a65220bf66cf5d8897304485b8d11` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | 2026-06-16T14:37:17.488225+00:00 | `b71757bfa95b...` | — | `git:4635ff72526a65220bf66cf5d8897304485b8d11` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
