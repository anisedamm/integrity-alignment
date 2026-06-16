# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T18:04:52.787258+00:00`
- records: **4**
- chain head hash: `9c366f53579d61602838845b242b54fa36faf0857591131b88f5aa5076507c84`
- chain status: **intact**
- signatures: **0/4** valid
- standing: **all active**
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T18:04:52.125430+00:00 | `e4c5659553f9...` | — | `git:14fa40efb49135ae7b4c07a18e454ea9dcc2535c` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T18:04:52.367535+00:00 | `9da367da5646...` | — | `git:14fa40efb49135ae7b4c07a18e454ea9dcc2535c` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T18:04:52.481619+00:00 | `463c407aef8e...` | — | `git:14fa40efb49135ae7b4c07a18e454ea9dcc2535c` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T18:04:52.721038+00:00 | `29910a51f23c...` | — | `git:14fa40efb49135ae7b4c07a18e454ea9dcc2535c` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
