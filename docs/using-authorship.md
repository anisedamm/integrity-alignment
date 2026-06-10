# Using the authorship system in a fresh container

This is the practical "I cloned the repo somewhere new — now what" guide. The
honest model first: the framework is a **toolkit with rules**, not an autonomous
agent. **You decide what counts as your research** (the `add` step is explicit by
design); everything after it — fixing the content, signing, proving, dating —
follows automatically.

## 0. Setup

```bash
pip install -r requirements.txt          # core + cryptography (for signing)
pip install opentimestamps-client        # optional: real Bitcoin timestamps (`ots`)
```

The CLI is `python -m integrity_pipeline <command>` (run from the repo, or after
`pip install -e .`).

## 1. One-time: make your key

```bash
python -m integrity_pipeline keygen
```

- The **private** key proves authorship is *yours* — keep it secret (hardware
  key / secret manager). **Never commit it.**
- The **public** key lets anyone verify you — publish/register it.

Provide the private key to commands via an environment variable (never a file in
the repo):

```bash
export AUTHOR_KEY=<your-private-key-hex>
```

## 2. Document your research (the one explicit step)

```bash
# original knowledge / a finding (the SOURCE - your protectable contribution)
python -m integrity_pipeline add --id finding-1 --originator anise.damm \
    --content-file finding-1.md --key-env AUTHOR_KEY

# a built work (code/etc.), recording who built it and what it came from
python -m integrity_pipeline add --kind construction --id impl-1 \
    --originator anise.damm --constructor claude --derived-from finding-1 \
    --content-file impl.py --key-env AUTHOR_KEY
```

This signs the claim, fixes the exact content by hash, and appends it to
`authorship_ledger.json` (the ledger stores only the **hash**, never the content —
so you can even `--digest <hash>` to register an unpublished idea privately and
reveal it later).

## 3. Prove, verify, inspect

```bash
python -m integrity_pipeline manifest                 # human-readable record
python -m integrity_pipeline verify-ledger            # tamper check -> INTACT
python -m integrity_pipeline prove --id finding-1 --out finding-1.proof.json
python -m integrity_pipeline verify --bundle finding-1.proof.json \
    --author anise.damm=<your-public-key-hex>          # VALID + author signature
```

The proof bundle is plain JSON anyone can verify **without trusting this
software** (integrity + Merkle inclusion + your signature).

## 4. Anchor the date (trustless WHEN)

```bash
python -m integrity_pipeline anchor      # write manifest, git-commit, OpenTimestamps-stamp
```

A fresh OpenTimestamps stamp is *pending*; a few hours later, complete the
Bitcoin proof:

```bash
ots upgrade authorship_manifest.json.ots
```

## 5. Let the automation take over

Once `authorship_ledger.json` is in the repo, anchoring can happen with **no
manual step** — the behaviour travels with the repo, not an AI's memory:

- **CI** — `.github/workflows/anchor.yml` anchors on every push that changes the
  ledger (GitHub-hosted, no local tools needed).
- **Claude Code web** — `.claude/hooks/session-start.sh` anchors when a web
  session starts (best-effort; never fails the session).
- **Git hook** — enable `git config core.hooksPath hooks` to stamp on commit.

So in a new container: `add` your research (step 2) — that part is yours — and
the rest (fix → sign → prove → date) is automatic.

## Honest limits (worth re-reading)

- The system **records and proves authorship + precedence of your expression**;
  it does not let you own an *idea*, and priority is not exclusivity (it can't
  prove someone *copied* vs. independently created).
- Signing means *you*, only if **your private key stays yours** (hardware
  custody; supply via env/secret, never commit).
- `ots`/network are needed for a *real* timestamp; without them the manifest is
  still committed (git history is itself dated evidence) and you can `ots stamp`
  later.
- This is contemporaneous **evidence**, not a substitute for copyright
  registration or a lawyer when it matters.

See `docs/authorship-attestation.md` for the design and `docs/authorship-thought-flow.md`
for the reasoning.
