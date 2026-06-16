# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T15:16:46.029814+00:00`
- records: **4**
- chain head hash: `3af1caf7b043675d4a2106fcb1dc32039c43ccf67ee2c92d7ebbaeab23e5a38d`
- chain status: **intact**
- signatures: **0/4** valid
- standing: **all active**
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T15:16:45.512323+00:00 | `e4c5659553f9...` | — | `git:9ba47458dd3c5172d8197ba2f4d31ad73e080f35` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T15:16:45.673017+00:00 | `411dcdde828f...` | — | `git:9ba47458dd3c5172d8197ba2f4d31ad73e080f35` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T15:16:45.775973+00:00 | `463c407aef8e...` | — | `git:9ba47458dd3c5172d8197ba2f4d31ad73e080f35` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T15:16:45.967523+00:00 | `ac4ef43c9489...` | — | `git:9ba47458dd3c5172d8197ba2f4d31ad73e080f35` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.
