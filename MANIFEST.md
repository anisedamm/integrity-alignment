# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T15:03:43.051460+00:00`
- records: **4**
- chain head hash: `85d9da319865fee7c202e53b64d69fba6dc67f67142fcf7412b278f03b506421`
- chain status: **intact**
- signatures: **0/4** valid
- standing: **all active**
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T15:03:42.548877+00:00 | `e4c5659553f9...` | — | `git:944071cfc6464e934a1a831feaa9332be830507c` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T15:03:42.704683+00:00 | `9c0533136f6a...` | — | `git:944071cfc6464e934a1a831feaa9332be830507c` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T15:03:42.806018+00:00 | `463c407aef8e...` | — | `git:944071cfc6464e934a1a831feaa9332be830507c` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T15:03:42.987679+00:00 | `4a561bf4078d...` | — | `git:944071cfc6464e934a1a831feaa9332be830507c` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
