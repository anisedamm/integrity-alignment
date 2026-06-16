"""Command-line front end for the authorship framework - the active recorder.

    # Press your information into the timestamped, chained record:
    python -m authorship imprint paper.md --author "anise.damm" --title "My framework"

    # Record a model-produced reflection, honestly, with its lineage:
    python -m authorship imprint draft.md --author "anise.damm" --title "Expansion" \
        --source mirror --actor claude --parents my-framework

    # Ask the three questions about any artifact (where from / who / is it new):
    python -m authorship attribute suspect.md

    # Publish priority without hiding the work (defensive publication):
    python -m authorship manifest --out MANIFEST.md

    # Prove the record has not been tampered with:
    python -m authorship verify

Defaults to the repo-level ledger file `authorship_ledger.jsonl`.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from .imprint import Imprinter
from .ledger import Ledger
from .manifest import build_manifest, write_manifest
from .provenance import SOURCE_AUTHOR
from .recognise import RECOGNITION_THRESHOLD, Recogniser

DEFAULT_LEDGER = "authorship_ledger.jsonl"


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _parents(value: str | None) -> list[str]:
    return [p.strip() for p in value.split(",") if p.strip()] if value else []


def cmd_imprint(args: argparse.Namespace) -> int:
    imprinter = Imprinter(Ledger(args.ledger))
    artifact_id = args.id or Path(args.file).stem
    receipt = imprinter.imprint(
        text=_read(args.file),
        author=args.author,
        title=args.title or artifact_id,
        artifact_id=artifact_id,
        kind=args.kind,
        source=args.source,
        source_actor=args.actor,
        parents=_parents(args.parents),
        created_claimed=args.created,
        external_anchor=args.anchor,
    )
    print(receipt.summary)
    return 0


def cmd_attribute(args: argparse.Namespace) -> int:
    imprinter = Imprinter(Ledger(args.ledger))
    print(imprinter.attribute(_read(args.file)).report)
    return 0


def cmd_manifest(args: argparse.Namespace) -> int:
    ledger = Ledger(args.ledger)
    if args.out:
        write_manifest(ledger, args.out)
        print(f"wrote manifest for {len(ledger.records)} record(s) to {args.out}")
        print(f"chain head hash: {ledger.head_hash}")
    else:
        print(build_manifest(ledger), end="")
    return 0


def cmd_recognise(args: argparse.Namespace) -> int:
    result = Recogniser(Ledger(args.ledger), threshold=args.threshold).recognise(
        _read(args.file)
    )
    print(result.verdict)
    if args.verbose and result.candidates:
        print("\n  ranked candidates:")
        for a in result.candidates:
            mark = "==" if a.exact_match else "~ "
            print(f"   {mark} {a.similarity:>6.2f}  {a.author} / {a.title} [{a.record_id}]")
    return 0 if result.tier in ("VERBATIM", "RECOGNISED") else 1


def cmd_verify(args: argparse.Namespace) -> int:
    ledger = Ledger(args.ledger)
    v = ledger.verify()
    stamp = datetime.now(timezone.utc).isoformat()
    if v.ok:
        print(f"ledger OK: {v.n_records} record(s), chain intact (checked {stamp})")
        return 0
    print(f"ledger BROKEN at record {v.broken_at}: {v.reason}")
    return 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="authorship", description=__doc__)
    p.add_argument("--ledger", default=DEFAULT_LEDGER, help="path to the JSONL ledger")
    sub = p.add_subparsers(dest="command", required=True)

    im = sub.add_parser("imprint", help="record authorship with a timestamp + provenance")
    im.add_argument("file")
    im.add_argument("--author", required=True, help="who owns it / holds priority")
    im.add_argument("--title")
    im.add_argument("--id")
    im.add_argument("--kind", default="artifact", help="framework / document / reasoning / data")
    im.add_argument("--source", default=SOURCE_AUTHOR, help="author / mirror / collaboration / external")
    im.add_argument("--actor", help="the producing agent (e.g. a model name)")
    im.add_argument("--parents", help="comma-separated ids this reflects (lineage)")
    im.add_argument("--created", help="author-claimed creation date (unverified)")
    im.add_argument("--anchor", help="external timestamp anchor (git SHA / TSA / URL)")
    im.set_defaults(func=cmd_imprint)

    rc = sub.add_parser("recognise", help="similarity-only attribution to an author")
    rc.add_argument("file")
    rc.add_argument("--threshold", type=float, default=RECOGNITION_THRESHOLD)
    rc.add_argument("-v", "--verbose", action="store_true")
    rc.set_defaults(func=cmd_recognise)

    at = sub.add_parser("attribute", help="where from / who is the source / is it new")
    at.add_argument("file")
    at.set_defaults(func=cmd_attribute)

    mf = sub.add_parser("manifest", help="render a publishable priority manifest")
    mf.add_argument("--out", help="write to this path instead of stdout")
    mf.set_defaults(func=cmd_manifest)

    vf = sub.add_parser("verify", help="check the ledger chain is untampered")
    vf.set_defaults(func=cmd_verify)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
