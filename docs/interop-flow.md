# Interop flow — the identity as an open standard, not a private format

> **Status: core built; the keyless issuer dormant.** `did:key`, the DID Document,
> and Verifiable-Credential issue/verify are in the code (`authorship/did.py`, the
> `did` CLI, build journal Step 51). The Sigstore / OIDC keyless issuer needs network
> and an identity provider — documented here, wired dormant, never faked offline.
> This is the reasoning, in the register of its companions
> ([`identity-flow.md`](identity-flow.md), [`authorship-flow.md`](authorship-flow.md)).

The identity system works — but it speaks only its own dialect. For the framework to
be the **open, drop-in backing** it claims to be (Step 15), a *stranger* must be able
to verify a claim without running this package. That means meeting the world's
vocabulary for decentralized identity: **DIDs** and **Verifiable Credentials**.

## 1. The question this adds

> Can someone who has never heard of this framework still verify "this identity made
> this claim" — with standard tools?

Everything so far answers *yes, if you use `authorship`*. This step answers *yes,
full stop* — by expressing the same facts in formats a generic verifier already
understands. Nothing new is claimed; the existing Ed25519 signatures are re-dressed
in standard clothing.

## 2. `did:key` — a self-certifying identifier

The minted system id (`identity:anise`) is local. Its public form is a **DID**, and
the simplest DID method needs no registry at all: **`did:key`** encodes an Ed25519
public key *into* the identifier (multicodec `ed25519-pub` + base58btc, multibase
`z`). So:

> the key is *in* the DID — a `did:key` credential verifies from the DID alone.

`did_key(pub)` mints it; `did_key_to_public(did)` recovers the key. This is the
cleanest possible expression of the framework's own rule — *pin the proof to a key
you published* — because here the published key and the identifier are the same string.

## 3. The DID Document — the binding, in standard shape

`did_document(identity, pub)` lays the binding out as a DID Document: the Ed25519
(authorship) key as a full `Ed25519VerificationKey2020`, and the git keys (ssh/gpg)
**linked by fingerprint**. The honesty is explicit and load-bearing: the binding
stores the git keys' *fingerprints*, not their full public keys, so they appear as
fingerprint references, not as verifiable methods — a reader can tell exactly what is
cryptographically present versus merely named. The accounts become `alsoKnownAs`.

## 4. Verifiable Credentials — the attestations, portable

Every attestation the framework already makes — the identity binding, a delegation, a
session attestation — is a *claim signed by a key*, which is exactly what a Verifiable
Credential is. `issue_credential(subject, signer, type)` wraps any claim as a VC; the
issuer defaults to the signer's own `did:key`, so the credential is **self-certifying**
— `verify_credential(vc)` needs only the credential. It is the portable certificate
(Step 29) re-expressed in the standard the rest of the world reads.

## 5. Two honesty gaps, named not hidden

The cardinal rule, applied to interop itself:

- **Canonicalization.** The proof is Ed25519 over **canonical JSON** (sorted keys).
  Standards-strict VCs canonicalize with JCS or JSON-LD URDNA2015; we do not vendor
  that machinery. So a credential issued here verifies *here, and by any verifier
  using the same canonicalization* — stated plainly, never dressed up as full
  JSON-LD interop. Closing it means adding a canonicalization step, not changing the
  trust model.
- **The keyless issuer (dormant).** The natural *cloud-stream* issuer is **Sigstore /
  OIDC**: a short-lived certificate bound to your account identity, no long-lived key
  to persist — which would dissolve the constellation's custody tradeoff entirely. It
  needs network and an identity provider, so it is left a documented, dormant hook,
  exactly as the OpenTimestamps anchor (Step 36) is: activate it in an open
  environment; never fake it offline.

## 6. What this does and does not change

It changes the *format*, never the *trust*. A DID is still only as good as the key it
carries; a VC is still only as good as its proof and the canonicalization both sides
share; recognition is still a proxy; the cloud key is still a delegate, never the
root. The framework stays open, drop-in and neutral — it now simply states what it
always knew in a language others speak, protecting authorship, commits and identity,
and nothing more.

## The through-line

> An identifier the world can read; a credential a stranger can check; a key carried
> in the name itself. Speak the open standard — but say exactly which part is
> cryptographically proven and which is only named, and never let standard clothing
> make a proxy look like a proof.
