# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T19:15:45.839029+00:00`
- records: **4**
- chain head hash: `d6a3cace9818245d78a2944f84247058a90d4a7a2c4494ee69639456a43537d5`
- chain status: **intact**
- signatures: **0/4** valid
- standing: **all active**
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T19:15:45.050999+00:00 | `e4c5659553f9...` | — | `git:880cbedb781d7340dee579c2b2b056694279c7ed` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T19:15:45.353632+00:00 | `9307d590534f...` | — | `git:880cbedb781d7340dee579c2b2b056694279c7ed` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T19:15:45.480922+00:00 | `463c407aef8e...` | — | `git:880cbedb781d7340dee579c2b2b056694279c7ed` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T19:15:45.766064+00:00 | `d67db688b457...` | — | `git:880cbedb781d7340dee579c2b2b056694279c7ed` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
