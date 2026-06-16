# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T19:29:05.290559+00:00`
- records: **4**
- chain head hash: `bbb44dd10fb6391f2f50819839a3104f22e10d45823ff32ac7d121423c0f5541`
- chain status: **intact**
- signatures: **0/4** valid
- standing: **all active**
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T19:29:04.504531+00:00 | `e4c5659553f9...` | — | `git:f4d99e6b906ab20df38ef164aa536b89788754b8` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T19:29:04.781430+00:00 | `904a79466e5d...` | — | `git:f4d99e6b906ab20df38ef164aa536b89788754b8` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T19:29:04.905396+00:00 | `463c407aef8e...` | — | `git:f4d99e6b906ab20df38ef164aa536b89788754b8` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T19:29:05.216236+00:00 | `5d92096cc369...` | — | `git:f4d99e6b906ab20df38ef164aa536b89788754b8` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
