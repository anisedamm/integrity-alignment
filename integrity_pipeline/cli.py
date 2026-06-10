"""Command-line entry point - one place to document and prove authorship.

`python -m integrity_pipeline <command>`. This is the bridge between "the
framework exists" and "document my work": you still decide *what* counts as your
research (the `add` step is explicit, by design), and everything downstream
(manifest, proof, anchor) follows from it.

  keygen          generate an Ed25519 keypair (keep the private one secret)
  add             register original knowledge / a construction / a contribution
  manifest        print the human-readable authorship manifest
  prove           emit a portable proof bundle for a record
  verify          verify a proof bundle (optionally an author signature)
  verify-ledger   tamper-check the whole ledger
  anchor          write the manifest, git-commit it, OpenTimestamps-stamp it

Signing keys are read from an env var (`--key-env`) or a file (`--key-file`),
never committed. See docs/using-authorship.md.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .authorship import Authorship
from .proof import build_proof, verify_proof


def _ledger(path: str) -> Authorship:
    return Authorship.load(path) if Path(path).exists() else Authorship()


def _content(args) -> str | None:
    if getattr(args, "content_file", None):
        return Path(args.content_file).read_text()
    return getattr(args, "content", None)


def _signing_key(args):
    key_hex = None
    if getattr(args, "key_env", None):
        key_hex = os.environ.get(args.key_env)
        if not key_hex:
            raise SystemExit(f"env var {args.key_env!r} is unset/empty")
    elif getattr(args, "key_file", None):
        key_hex = Path(args.key_file).read_text().strip()
    if not key_hex:
        return None
    from .signing import load_private_key  # opt-in crypto
    return load_private_key(key_hex)


def cmd_keygen(args) -> int:
    from .signing import generate_signing_key, private_key_hex, public_key_hex

    k = generate_signing_key()
    print("# PRIVATE KEY - keep secret (hardware key / secret manager); never commit:")
    print(private_key_hex(k))
    print("# PUBLIC KEY - publish/register so others can verify your authorship:")
    print(public_key_hex(k))
    return 0


def cmd_add(args) -> int:
    a = _ledger(args.ledger)
    key = _signing_key(args)
    if args.kind == "concept":
        if args.digest:
            a.register_concept(
                record_id=args.id, originator=args.originator, digest=args.digest,
                created_on=args.created_on, signing_key=key,
            )
        else:
            content = _content(args)
            if content is None:
                raise SystemExit("concept needs --content/--content-file (or --digest)")
            a.register_concept(
                content, record_id=args.id, originator=args.originator,
                created_on=args.created_on, signing_key=key,
            )
    elif args.kind == "construction":
        content = _content(args)
        if content is None:
            raise SystemExit("construction needs --content/--content-file")
        derived = [s for s in (args.derived_from or "").split(",") if s]
        a.register_construction(
            content, record_id=args.id, originator=args.originator,
            constructor=args.constructor or "unknown", derived_from=derived,
            created_on=args.created_on, signing_key=key,
        )
    else:  # contribution
        content = _content(args)
        if content is None or not args.work_id:
            raise SystemExit("contribution needs --content/--content-file and --work-id")
        a.register_contribution(
            content, record_id=args.id, work_id=args.work_id, contributor=args.originator,
            role=args.role or "contributor", created_on=args.created_on, signing_key=key,
        )
    a.save(args.ledger)
    signed = " (signed)" if key is not None else ""
    print(f"recorded {args.kind} {args.id!r}, originator {args.originator}{signed} -> {args.ledger}")
    return 0


def cmd_manifest(args) -> int:
    print(_ledger(args.ledger).manifest_text())
    return 0


def cmd_prove(args) -> int:
    bundle = build_proof(_ledger(args.ledger).ledger, args.id)
    out = json.dumps(bundle, indent=2, sort_keys=True)
    if args.out:
        Path(args.out).write_text(out)
        print(f"proof bundle -> {args.out}")
    else:
        print(out)
    return 0


def cmd_verify(args) -> int:
    bundle = json.loads(Path(args.bundle).read_text())
    verifier = None
    if args.author:
        keys = dict(kv.split("=", 1) for kv in args.author)
        from .signing import make_author_verifier
        verifier = make_author_verifier(keys)
    problems = verify_proof(bundle, verify_signature=verifier)
    if problems:
        print("INVALID:")
        for p in problems:
            print("  -", p)
        return 1
    print("VALID: integrity + inclusion" + (" + author signature" if verifier else ""))
    return 0


def cmd_verify_ledger(args) -> int:
    problems = _ledger(args.ledger).verify_ledger()
    if problems:
        print("TAMPERED:")
        for p in problems:
            print("  -", p)
        return 1
    print("INTACT")
    return 0


def cmd_anchor(args) -> int:
    report = _ledger(args.ledger).anchor(
        args.manifest, sign=args.sign, opentimestamps=not args.no_ots
    )
    print(report.headline)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m integrity_pipeline",
        description="Authorship attestation CLI - document and prove 'this was mine first'.",
    )
    p.add_argument("--ledger", default="authorship_ledger.json", help="ledger file")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("keygen", help="generate an Ed25519 keypair").set_defaults(func=cmd_keygen)

    add = sub.add_parser("add", help="register knowledge / a construction / a contribution")
    add.add_argument("--kind", choices=["concept", "construction", "contribution"], default="concept")
    add.add_argument("--id", required=True)
    add.add_argument("--originator", required=True)
    add.add_argument("--content")
    add.add_argument("--content-file", dest="content_file")
    add.add_argument("--digest", help="commit a concept by hash without disclosing content")
    add.add_argument("--constructor")
    add.add_argument("--derived-from", dest="derived_from", help="comma-separated parent record ids")
    add.add_argument("--work-id", dest="work_id")
    add.add_argument("--role")
    add.add_argument("--created-on", dest="created_on", default=None)
    add.add_argument("--key-env", dest="key_env", help="env var holding the Ed25519 private key hex")
    add.add_argument("--key-file", dest="key_file")
    add.set_defaults(func=cmd_add)

    sub.add_parser("manifest", help="print the authorship manifest").set_defaults(func=cmd_manifest)

    prove = sub.add_parser("prove", help="emit a portable proof bundle")
    prove.add_argument("--id", required=True)
    prove.add_argument("--out")
    prove.set_defaults(func=cmd_prove)

    verify = sub.add_parser("verify", help="verify a proof bundle")
    verify.add_argument("--bundle", required=True)
    verify.add_argument("--author", action="append", help="originator=public_key_hex (repeatable)")
    verify.set_defaults(func=cmd_verify)

    sub.add_parser("verify-ledger", help="tamper-check the ledger").set_defaults(func=cmd_verify_ledger)

    anchor = sub.add_parser("anchor", help="manifest + git commit + OpenTimestamps")
    anchor.add_argument("--manifest", default="authorship_manifest.json")
    anchor.add_argument("--sign", action="store_true", help="GPG/SSH-sign the git commit")
    anchor.add_argument("--no-ots", action="store_true", help="skip OpenTimestamps")
    anchor.set_defaults(func=cmd_anchor)

    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
