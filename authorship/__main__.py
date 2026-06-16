"""Command-line front end for the authorship framework.

    # Document original authorship, with a timestamp, in the chained ledger:
    python -m authorship register paper.md --author "anise.damm" --title "My Framework"

    # Ask the model whether a candidate sources from a registered framework:
    python -m authorship recognise suspect.md

    # Prove the ledger has not been tampered with since each entry was written:
    python -m authorship verify

Defaults to the repo-level ledger file `authorship_ledger.jsonl`.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from .ledger import Ledger
from .recognise import RECOGNITION_THRESHOLD, Recogniser

DEFAULT_LEDGER = "authorship_ledger.jsonl"


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def cmd_register(args: argparse.Namespace) -> int:
    ledger = Ledger(args.ledger)
    artifact_id = args.id or Path(args.file).stem
    rec = ledger.register(
        artifact_id=artifact_id,
        author=args.author,
        title=args.title or artifact_id,
        text=_read(args.file),
        created_claimed=args.created,
        external_anchor=args.anchor,
    )
    print(f"registered '{rec.title}' by {rec.author}")
    print(f"  id            {rec.id}")
    print(f"  recorded_at   {rec.recorded_at}")
    print(f"  content_hash  {rec.content_hash}")
    print(f"  entry_hash    {rec.entry_hash}")
    print(f"  prev_hash     {rec.prev_hash}")
    if rec.external_anchor:
        print(f"  anchor        {rec.external_anchor}")
    return 0


def cmd_recognise(args: argparse.Namespace) -> int:
    ledger = Ledger(args.ledger)
    result = Recogniser(ledger, threshold=args.threshold).recognise(_read(args.file))
    print(result.verdict)
    if args.verbose and result.candidates:
        print("\n  ranked candidates:")
        for a in result.candidates:
            mark = "==" if a.exact_match else "~ "
            print(f"   {mark} {a.similarity:>6.2f}  {a.author} / {a.title} [{a.record_id}]")
    # Non-zero exit when nothing is recognised, so it composes in shell/CI.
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

    r = sub.add_parser("register", help="record original authorship with a timestamp")
    r.add_argument("file")
    r.add_argument("--author", required=True)
    r.add_argument("--title")
    r.add_argument("--id")
    r.add_argument("--created", help="author-claimed creation date (unverified)")
    r.add_argument("--anchor", help="external timestamp anchor (git SHA / TSA / URL)")
    r.set_defaults(func=cmd_register)

    g = sub.add_parser("recognise", help="attribute an artifact to a registered author")
    g.add_argument("file")
    g.add_argument("--threshold", type=float, default=RECOGNITION_THRESHOLD)
    g.add_argument("-v", "--verbose", action="store_true")
    g.set_defaults(func=cmd_recognise)

    v = sub.add_parser("verify", help="check the ledger chain is untampered")
    v.set_defaults(func=cmd_verify)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
