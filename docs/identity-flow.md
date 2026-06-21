# Identity flow — recognising the person, not just believing the assertion

> **Status: built.** The dual identity, the two streams, the delegated cloud key,
> the honest verification tiers, root ratification, person-level corroboration, and
> the `session:` anchor are all in the code (`authorship/identity.py`,
> `authorship/sessions.py`, `whoami` / `ratify` / `corroborate` / `attest-session`,
> build journal Steps [45](build-flow.md)–48). It remains an open, drop-in, neutral
> backing — it protects authorship, commits and identity, and nothing more.
> This document is the reasoning, in the order the ideas arrived, in the register
> of its companions ([`thought-flow.md`](thought-flow.md),
> [`authorship-flow.md`](authorship-flow.md)) — the *why* that came before the code.

Those companion documents worked out two questions: *is a check a proxy for
correctness?* and *whose work is this, and since when?* This one asks the
question one layer in from the second:

> **Is this them — and can the system say so on its own, not only because a human
> typed "yes, this is me"?**

## 1. Three gaps in how identity works today

The framework already proves authorship in two honest registers, and they are
the floor this builds on:

- the **`author` axis** (`provenance.py`, `config.py`) — an *attestation*: the
  human says "this is mine." Recorded immutably, but a claim.
- an **Ed25519 signature** (`signing.py`, Step 7) — *proof*: checked against a
  **published** public key, "this is mine" becomes provable to a third party.

But read against your actual situation — commits built in a web session showing
**Unverified** on GitHub — three gaps show up, and they are what this sketch
closes:

| Gap | Today | The cost |
|-----|-------|----------|
| **One-sided** | identity is the human's assertion; the signature only re-states what the holder already claims | nothing on the *system's* side independently says "yes, this is them." Identity is asserted, never *agreed* |
| **Custody-bound** | proof exists only where the **private key lives** — your computer | a web/remote session has no key, so work built there cannot be signed as you. The cloud is mute about who you are |
| **Work, not person** | `recognise.py` matches an artifact to a *registered work* | the system can say "this resembles that document," never "this resembles *this person's* body of work, bound to a stable identity" |

The through-line of the fix is the school analogy you reached for: a student is
two identifiers at once — a **name** (what humans call them) and a **number**
(what the *system* uses to mean them, independently of the name). Identity there
is *mutual*: the registrar's number and the student's name resolve to one person,
and either can corroborate the other. The framework has the name. It needs the
number, and a way for the two sides to agree.

## 2. The dual identity — a minted system-id beside the human name

The first move is the student number: a stable identifier the *system* mints and
uses to mean you, distinct from the `author` name humans use.

It is recorded the only way anything is recorded here — as a chained, timestamped
ledger entry, a new `kind: "identity"` (an **identity claim**), published in the
manifest like any priority claim. What it binds:

```
identity:anise            # the minted system-id (the "student number")
  ├─ names / emails        # the human identifiers (the "name")
  ├─ public keys           # root (computer-held) + any delegated (cloud) keys
  └─ account handles       # GitHub login, verified email — the cloud channels
```

It is **owned by the person**: minted by them, signed by their root key, and
revocable through the mechanism the ledger already has — a retraction/rotation is
a new chained record, never an edit (Step 10), so "this key is no longer mine" is
as tamper-evident as the original claim. This identity record is the anchor every
other signal attributes *to* — the registry-of-self the rest of the sketch hangs
on.

## 3. Mutual identity — the assertion meets the system's corroboration

Today identity is one voice: the human asserts. Make it the same shape as
everything else the framework trusts — a **product of two factors**, echoing
`signal = alignment(integrity) × direction(truth)`:

> **identity = assertion(person) × corroboration(system)**

- **assertion** — the person's side. The identity claim, signed by the root key:
  "this id is mine." Custody *proof*, when the key is present.
- **corroboration** — the system's side. Signals the framework can read **on its
  own**, without the human re-asserting each time, that this work belongs to that
  id:
  - **recognition signal** — `recognise.py` / `fingerprint.py` turned from
    *works* onto the *person*: does new work cohere with the corpus already bound
    to this id? This is your "recognise the individual by their type/category of
    input or patterns." It is the literal answer to "the system says yes, this is
    them."
  - **stream signal** — `streams.py`: work claimed under an id should run
    *parallel* to that person's prior human stream (grounded via lineage), not
    drift in untethered.
  - **account signal** — the authenticated channel: verified email, account
    handle, the session attestation of §5.

Identity is **mutual** — the two-sided agreement you described — when the
person's assertion and the system's independent corroboration *meet*: the human
claims it **and** the system, unprompted, recognises it. Neither alone is enough,
exactly as in the product: a key with no corroborating signal is custody without
recognition; a strong recognition with no assertion is a guess about a person,
which §4 forbids.

One discipline is inherited wholesale and is non-negotiable: **recognition is a
proxy, never proof.** `recognise.py` already refuses to emit "proof" for a
similarity; the person-level recogniser inherits that refusal verbatim. A
recognition signal earns *suspicion in your favour* — it raises the corroboration
tier — it never *proves* identity. Proof-words stay reserved for the
cryptographic signature. The system may say **"RECOGNISED as consistent with
`identity:anise` — a proxy, not proof"**; it may never say "proven you" from a
pattern.

## 4. The boundary that keeps this honest — recognise the work, never model the person

This is the load-bearing section, because a "signal identifier that recognises an
individual by their patterns" walks straight up to a line the framework **already
drew and refused to cross**. Step 39 sorted a set of candidate questions and put
four *out of bounds*, recording each refusal with its reason:

- it does not read inner intent or instinct (purpose is *measured*, never intent);
- it does not rank the worth of a person;
- it does not ration access by merit;
- it does not **model a person to steer them** — "a mirror reflects the author's
  information; it does not model the human."

A behavioural identifier could violate every one of those. So the boundary is
part of the design, not a disclaimer bolted on after:

**What it does.** It recognises the **signal of the work** and binds it — *with
the person's consent* — to a **self-owned, revocable** identifier, for
**attribution and verification the person opts into**. The recognition profile is
the person's property: held in their own record, rotated or retracted at will,
and used only to attribute *their own* work *to them*.

**What it must never become.** A covert profile that identifies someone who has
not opted in; a model of a person used to *steer* them; a ranking of persons; or
a gate that rations access by recognised "merit." Those stay refused, and the
build records the refusal the same way Step 39 did — in the open, with reasons,
so the boundary is itself auditable.

The clean statement of the line is the one Step 40 already found when it put
*ideas* (not people) on the depth scale: **it places the work, it never judges
the person.** And it stays, like every measure here, **descriptive, never a
gate**: a low recognition score never withdraws protection, never blocks a
commit, never bars a person — it only lowers the *corroboration tier shown*, and
a human can always present custody (a signature) to settle it directly. The
identifier corroborates; it does not rule.

## 5. The dual stream — cloud and computer

Now the heart of your ask: fold verification into web sessions so building
frameworks there is not, in your word, *obsolete*. The framework already thinks
in two parallel streams (human vs. mirror, Step 30); identity has its own two,
and they are exactly the "cloud and computer" you named:

| Stream | What it is | What it can prove |
|--------|-----------|-------------------|
| **Computer (custody)** | the private key you **hold locally** | *proof* — "signed by the holder of the published key." Absent in a web session |
| **Cloud (account)** | the authenticated channel a web session runs through — verified email, account/OAuth identity, the platform's "this session authenticated as account X" | proof *as far as you trust the platform* — that the **account** was used, not that you typed each word |

The cloud stream is not a lesser hack; it is **the same shape the framework
already trusts**. A `git:` anchor (Step 13) is believed because it binds a record
to a witness whose clock *you do not control* — the host's. The account
attestation is that move applied to *identity*: a witness whose binding you do
not control, honest about precisely how far it reaches. So verification of a
commit stops being a single yes/no and becomes a **tier**, the way recognition is
already tiered:

- **KEY-VERIFIED** — computer stream present: signed locally by your published
  key → GitHub **Verified**, custody proof in the ledger. Strongest. (This is the
  "sign on your Mac" path you already have.)
- **ACCOUNT-ATTESTED** — cloud stream only (a web session): no local key, but the
  platform attests the session was your account, and the recognition + stream
  signals corroborate consistency with your id. Weaker than key-verified, far
  stronger than anonymous — and **labelled as exactly that**, never dressed up as
  custody.
- **UNATTESTED** — neither: anonymous.

And the bridge to a real **Verified** badge from a web session — the part that
makes web-built work first-class — is the **delegated session key**, which is
just "cloud key vs computer key" made concrete:

- You authorize a **delegated signing key** that lives in the cloud environment
  (a per-environment subkey, or a short-lived certificate bound to your account
  identity). It is registered on your account as a signing key, **distinct from
  your root key.**
- Web-session commits are signed by the *delegated* key. GitHub shows
  **Verified** (a registered key signed it). The ledger records the **delegation
  chain** — `identity:anise` → *authorizes* → delegated key → *signed* this
  commit — so the record always shows **which stream** signed. The cloud key is
  never allowed to wear the computer key's clothes.
- This is the anti-Goodhart move from Step 7, reused: trust the delegated
  signature only as far as it is **pinned**, through the delegation record, to the
  root identity you published. Your **root** private key never leaves your
  computer; the delegated key is scoped and revocable (retraction), and
  compromising it revokes a *delegate*, not *you*.

This is not novel cryptography — it is how Sigstore / `gitsign` keyless signing
and GitHub's own web-flow signed commits already work: an identity proven through
an account, not a long-lived secret. The sketch's contribution is to **record the
delegation honestly in the ledger** and bind it to the minted id, so the cloud
stream is auditable, not just trusted.

## 6. The honesty ledger — what each signal proves, and what it only stands in for

Every flow doc here ends by saying plainly which of its signals is a measurement
and which is a substitute. Identity's:

| Signal | Stream | Proves | Is only a proxy for |
|--------|--------|--------|---------------------|
| root-key signature | computer | signed by the holder of the published key — **identity proof** | — (it *is* the proof) |
| delegated-key signature | cloud | a key you **authorized** signed this — proof *as far as the delegation holds* | your own direct act |
| account / session attestation | cloud | your account authenticated this session — proof *as far as you trust the platform* | you being at the keyboard |
| recognition signal | corroboration | resemblance to the corpus bound to your id | authorship — **never proof** |

The mutual claim is true only when assertion and corroboration agree, and each
row says exactly how far it reaches and no further — the cardinal rule, applied
to identity itself.

## 7. Where it lives — what is built, and what is next

In the same idiom, so it drops into the existing package rather than sitting
beside it:

- **`identity.py`** *(built — Step 45)* — bind names, emails, accounts and keys to
  a minted id across the two streams; attest the binding in the ledger
  (`kind="identity"`); `classify_key` into the honest tiers; `verify_identity` for
  tamper-evidence and ratification. The registry-of-self of §2.
- **`whoami`** *(built)* — read the binding back: the streams, the verification,
  each key's tier.
- **person-level corroboration** *(built — Step 47)* — `corroborate_identity`
  recognises a work against an *identity's own imprinted corpus*, reusing the same
  `RECOGNITION_THRESHOLD` (no new threshold), returning `CORROBORATED` / `WEAK` /
  `UNCORROBORATED`. The §3 corroboration signal: a proxy, never proof; it places
  the work, never the person; descriptive, never a gate; portable, wired to no one.
- **delegation, ratified** *(built — Step 46)* — `ratify` root-signs the binding
  and flips a cloud key from `PROPOSED` to `DELEGATED`; `effective_tier` refuses to
  show DELEGATED unless the latest attestation really is root-signed, so the flag
  cannot out-run its signature.
- **`sessions.py` / a `session:` anchor** *(built — Step 48)* — captures the
  cloud-stream attestation (account, verified email, session) as a witnessed anchor
  alongside `git:` / `ots:` / `tsa:` in `anchors.py`: unsigned it resolves
  *unverified* (never broken, never faked), signed it verifies to its issuer
  (pinnable) — proof as far as you trust the issuer, never custody. `attest-session`
  writes one.
- **`verify-commit`** *(built — Step 50)* — bridges a git commit's *actual* signature
  to the binding's tiers (`KEY-VERIFIED` / `DELEGATED` / `PROPOSED` / `UNATTESTED` /
  `BROKEN`), answering per commit "is this verifiably mine, and through which stream?"
  Session attestations also gained `expires_at` + `nonce` so a stale witness can't be
  replayed into a current proof.
- **`proxy_registry.yaml`** *(next, with the recogniser)* — the recognition-as-identity confidence line is a
  *sensitive, authored, calibrated* threshold (it could mis-identify a person), so
  it carries `requires_two_person` and a `review_due`, governed exactly like the
  auditor's own knobs (Step 6). A line that decides "this is them" must never rest
  on one unattributed signature.

Everything stays **advisory by default**; the only *blocking* identity signal is
the custody signature that already exists. The recognition tier informs; it never
gates a commit, never bars a person.

## 8. The constellation — many sessions, one unified identifier *(built — Step 49)*

A person is not a single web session but a *constellation* of them: many ephemeral
environments over time, each with its own session attestation. The unifying hub is
the **unified web-session key** — the one delegated cloud key the whole constellation
signs under — which ties the account-holder's accounts to all their sessions under one
identifier. `constellation()` gathers every session that names the identity, an
account bound to it, or that key, and reports each member's own verification, so the
many sessions resolve to one identifier.

The custody choice is named, not hidden: one unified cloud key shared across the
constellation trades per-session isolation for continuity and register-once-Verified;
each session stays individually attested (a single session's records can be retracted
without touching the key), and the key is revocable in one place. It is still a
**delegate, never the root**. And the rollup is **descriptive, never tracking** — it
gathers only sessions the person has themselves attested; it does not locate, profile,
or model anyone.

## The through-line

> A name is what humans call you; a key is what proves you; a signal is what
> resembles you. Bind all three to one minted identity — let the person assert it
> and the system corroborate it — but never let the cloud key wear the computer
> key's clothes, and never let recognising your work slide into modelling you.
> Identity is mutual when the assertion and the corroboration meet, and honest
> only when each says exactly how far it reaches.
