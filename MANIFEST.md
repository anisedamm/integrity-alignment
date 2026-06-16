# Authorship manifest — defensive publication

This document is a tamper-evident, timestamped record of original
authorship. It is published openly: the goal is to establish priority
*and* keep the information available to science, not to hide it.

- generated_at: `2026-06-16T19:39:36.137594+00:00`
- records: **4**
- chain head hash: `90cf64d8ea1b53da862e330ba5bf327f4c71eecd1b76070d49300f1cb5dfade5`
- chain status: **intact**
- signatures: **0/4** valid
- standing: **all active**
- signing: none yet. Run `python -m authorship keygen` then re-imprint with `--sign` to make records provably yours.

Anchor the chain head hash above to a witness you do not control (commit
this file to git, or stamp the hash with OpenTimestamps / an RFC-3161
TSA) to turn 'recorded' into real-world provable 'recorded by this date'.

| # | id | title | owner | source | kind | license | recorded_at | content_hash | signed | align | anchor |
|---|----|-------|-------|--------|------|---------|-------------|--------------|--------|-------|--------|
| 0 | `information-framework` | Three-layer integrity & alignment framework | anise.damm | author | framework | CC-BY | 2026-06-16T19:39:35.344709+00:00 | `e4c5659553f9...` | — | 0.00/2 | `git:5a1690db8c95a810230e8e7bbcd7913f70db5295` |
| 1 | `information-readme` | Information: framework overview | anise.damm | author | document | CC-BY | 2026-06-16T19:39:35.632432+00:00 | `8f134cef5ac4...` | — | 0.00/0 | `git:5a1690db8c95a810230e8e7bbcd7913f70db5295` |
| 2 | `authorship-flow` | Authorship flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T19:39:35.759100+00:00 | `463c407aef8e...` | — | 0.00/0 | `git:5a1690db8c95a810230e8e7bbcd7913f70db5295` |
| 3 | `build-flow` | Build flow | anise.damm | collaboration | reasoning | CC-BY | 2026-06-16T19:39:36.065497+00:00 | `f70c596f77a3...` | — | 0.00/0 | `git:5a1690db8c95a810230e8e7bbcd7913f70db5295` |

## How to verify

```bash
python -m authorship verify     # recompute the chain; any edit breaks it
python -m authorship manifest   # re-derive this file; head hash must match
```

A record's `source` says how it was produced (author vs mirror); its
`owner` says who holds priority. A mirror-produced record names the
author-information it reflects in its lineage, so a reflection can never
be read as an origination.

`align` is `value/influence` — `value = purpose x truth` (descriptive,
corpus-coherence, not absolute truth) and `influence` is how many
downstream pieces build on it. Alignment accrues as distinct other authors
corroborate or derive from a piece; it is shown, never enforced.
