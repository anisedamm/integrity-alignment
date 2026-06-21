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
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .imprint import Imprinter
from .ledger import Ledger
from .manifest import build_manifest, write_manifest
from .alignment import alignment_of, compute_alignment
from .accrual import history, snapshot, trend
from .coherence import corpus_coherence
from .intent import gauge_input, NOISE_THRESHOLD
from .lineage import lineage_trace
from .query import query_records
from .federation import federate
from .otstamp import stamp_head
from .streams import locate_in_streams, stream_view
from .mediatype import detect_info_type
from .transcript import check_journey, elements, journey_summary
from .truth import assess_truth, frontier, load_frame, marginal_contribution
from .algebra import load_units, validate_units
from .anchors import verify_ledger_anchors
from .audit import audit_ledger
from .gates import run_gates
from .questions import sort_questions
from .certificate import build_certificate, verify_certificate
from .config import Config
from .init import bookkeep, init_environment
from .selfcheck import verify_self
from .signal import compute_signal
from .identity import (
    Identity,
    verify_identity,
    effective_tier,
    classify_commit,
    ratify,
    corroborate_identity,
    constellation,
    IDENTITY_FILE,
)
from .provenance import SOURCE_AUTHOR
from .recognise import RECOGNITION_THRESHOLD, Recogniser
from .revocation import disputed_ids, resweep
from .signing import Signer

DEFAULT_LEDGER = "authorship_ledger.jsonl"
DEFAULT_KEY = ".authorship_key"   # gitignored; holds your private identity key


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _parents(value: str | None) -> list[str]:
    return [p.strip() for p in value.split(",") if p.strip()] if value else []


def cmd_keygen(args: argparse.Namespace) -> int:
    path = Path(args.out)
    if path.exists() and not args.force:
        print(f"refusing to overwrite existing key at {path} (use --force)")
        return 1
    signer = Signer.generate()
    signer.save(path)
    print(f"wrote private identity key to {path} (KEEP SECRET - never commit it)")
    print(f"public key: {signer.public_key_hex}")
    print("publish the public key (it is in the manifest) so others can verify you.")
    return 0


def _signer(args: argparse.Namespace) -> Signer | None:
    if getattr(args, "key", None):
        return Signer.load(args.key)
    if getattr(args, "sign", False):
        return Signer.load(DEFAULT_KEY)
    return None


def _imprinter(args: argparse.Namespace) -> Imprinter:
    log = "alignment_log.jsonl" if getattr(args, "accrue", False) else None
    return Imprinter(Ledger(args.ledger), accrual_log=log)


def _pipeline() -> list[str] | None:
    """The project's declared transcription pipeline, if a config is present."""
    try:
        return Config.load(".").pipeline
    except FileNotFoundError:
        return None


def cmd_imprint(args: argparse.Namespace) -> int:
    imprinter = _imprinter(args)
    artifact_id = args.id or Path(args.file).stem
    raw = Path(args.file).read_bytes()
    try:                                    # text artifact gets the full treatment
        text, data = raw.decode("utf-8"), None
    except UnicodeDecodeError:              # binary (a photo, ...) -> hash the bytes
        text, data = "", raw
    info_type = args.type or detect_info_type(args.file, raw)
    receipt = imprinter.imprint(
        text=text,
        data=data,
        author=args.author,
        title=args.title or artifact_id,
        artifact_id=artifact_id,
        kind=args.kind,
        source=args.source,
        source_actor=args.actor,
        parents=_parents(args.parents),
        license=args.license,
        info_type=info_type,
        created_claimed=args.created,
        external_anchor=args.anchor,
        signer=_signer(args),
    )
    print(receipt.summary)
    print(f"  info_type     {info_type}")
    if receipt.record.license:
        print(f"  license       {receipt.record.license}")
    if receipt.record.author_signature:
        print(f"  signed by     {receipt.record.public_key}")
    return 0


def cmd_derive(args: argparse.Namespace) -> int:
    imprinter = _imprinter(args)
    artifact_id = args.id or Path(args.file).stem
    receipt = imprinter.derive(
        text=_read(args.file),
        author=args.author,
        title=args.title or artifact_id,
        artifact_id=artifact_id,
        parents=_parents(args.parents),
        source=args.source,
        source_actor=args.actor,
        license=args.license,
        signer=_signer(args),
    )
    print(receipt.summary)
    if receipt.record.license:
        print(f"  license       {receipt.record.license} (composed from parents)")
    return 0


def cmd_transcribe(args: argparse.Namespace) -> int:
    imprinter = _imprinter(args)
    data = Path(args.file).read_bytes()
    receipt = imprinter.transcribe(
        element=args.element, stage=args.stage, author=args.author,
        data=data, info_type=args.type, name=args.file, signer=_signer(args),
    )
    print(f"transcribed '{args.element}' [{args.stage}] as {receipt.record.info_type}")
    print(f"  {receipt.record.id}  content_hash {receipt.record.content_hash}")
    print("  " + journey_summary(imprinter.ledger, args.element))
    return 0


def cmd_journey(args: argparse.Namespace) -> int:
    ledger = Ledger(args.ledger)
    print(journey_summary(ledger, args.element))
    check = check_journey(ledger, args.element, _pipeline())
    if check.stages and (not check.ok or check.unknown):
        print("  pipeline check: " + check.summary)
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


def cmd_retract(args: argparse.Namespace) -> int:
    imprinter = _imprinter(args)
    receipt = imprinter.retract(
        target_id=args.target, author=args.author, reason=args.reason,
        signer=_signer(args),
    )
    print(receipt.summary)
    print(resweep(imprinter.ledger).summary)
    return 0


def cmd_dispute(args: argparse.Namespace) -> int:
    imprinter = _imprinter(args)
    receipt = imprinter.dispute(
        a_id=args.a, b_id=args.b, author=args.author, reason=args.reason,
        signer=_signer(args),
    )
    print(receipt.summary)
    print(f"contested: {sorted(disputed_ids(imprinter.ledger))}")
    return 0


def cmd_resweep(args: argparse.Namespace) -> int:
    report = resweep(Ledger(args.ledger))
    print(report.summary)
    return 0 if report.clean else 1


def cmd_audit(args: argparse.Namespace) -> int:
    expected = Signer.load(args.key).public_key_hex if args.key else args.pubkey
    manifest = args.manifest if Path(args.manifest).exists() else None
    report = audit_ledger(
        Ledger(args.ledger), manifest_path=manifest, expected_public_key=expected
    )
    print(report.summary)
    return 0 if report.ok else 1


def cmd_gates(args: argparse.Namespace) -> int:
    expected = Signer.load(args.key).public_key_hex if args.key else args.pubkey
    manifest = args.manifest if Path(args.manifest).exists() else None
    report = run_gates(
        Ledger(args.ledger), repo=args.repo, manifest_path=manifest,
        expected_public_key=expected,
    )
    print(report.summary)
    if args.verbose:
        print("\n  what each gate proves, and the gap it leaves:")
        for g in report.results:
            print(f"   [{g.id}] {g.status}")
            print(f"     proves: {g.proves}")
            print(f"     gap:    {g.gap}")
    return 0 if report.ok else 1


def cmd_questions(args: argparse.Namespace) -> int:
    sort = sort_questions()
    if args.signal:
        for q in sort.signal:
            print(q.line)
    elif args.noise:
        for q in sort.noise:
            print(q.line)
    else:
        print(sort.summary)
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    report = init_environment(
        args.root, author=args.author, license=args.license,
        source=args.source, install_hook=args.hook, signer=_signer(args),
    )
    print(f"author-stamped '{args.root}' as {args.author}")
    print(f"  {report.summary}")
    if args.hook:
        print("  installed pre-commit hook (auto-bookkeeper)")
    return 0


def cmd_bookkeep(args: argparse.Namespace) -> int:
    report = bookkeep(args.root, signer=_signer(args))
    print(report.summary)
    return 0


def cmd_selfcheck(args: argparse.Namespace) -> int:
    result = verify_self()
    print(result.summary)
    return 0 if result.ok else 1


def cmd_signal(args: argparse.Namespace) -> int:
    sig = compute_signal(Ledger(args.ledger), repo=args.repo)
    print(sig.verdict)
    return 0 if sig.value else 1


def cmd_align(args: argparse.Namespace) -> int:
    a = compute_alignment(_read(args.file), Ledger(args.ledger))
    print(a.summary)
    return 0


def cmd_accrue(args: argparse.Namespace) -> int:
    ledger = Ledger(args.ledger)
    if args.history:
        pts = history(args.record, args.log)
        if not pts:
            print(f"no accrual history for '{args.record}' yet")
            return 0
        for p in pts:
            print(f"  {p.at}  value={p.value:.2f}  (purpose={p.purpose:.2f} x "
                  f"truth={p.truth:.2f})  influence={p.influence}")
        print(trend(args.record, args.log))
        return 0
    point = snapshot(args.record, ledger, args.log)
    print(f"snapshot '{args.record}': alignment={point.value:.2f} "
          f"(purpose={point.purpose:.2f} x truth={point.truth:.2f}), "
          f"influence={point.influence}, corroborators={point.corroborators or 'none'}"
          + (f", mirror-expressed={point.expressed_by}" if point.expressed_by else ""))
    return 0


def cmd_coherence(args: argparse.Namespace) -> int:
    print(corpus_coherence(Ledger(args.ledger)).summary)
    return 0


def _concept_frontier(units_path: str) -> None:
    """Print the concept lattice's outer rim (leaf units by depth), if a map exists."""
    if not Path(units_path).exists():
        print(f"no concept map at {units_path}; skipping the concept frontier")
        return
    alg = load_units(units_path)
    print(f"concepts — the furthest tips of '{alg.domain}', by depth (the lattice's edge):")
    for uid, d in alg.frontier():
        print(f"    [depth {d}] {uid:<20} {alg.units[uid].name}")
    print("  note: the concept frontier is the outer rim of the authored prerequisite map.")


def cmd_frontier(args: argparse.Namespace) -> int:
    ledger = Ledger(args.ledger)
    if Path(args.frame).exists():
        print(frontier(ledger, load_frame(args.frame)).summary)
        print()
    else:
        print(f"no truth frame at {args.frame}; skipping the picture frontier\n")
    _concept_frontier(args.units)
    return 0


def cmd_truth(args: argparse.Namespace) -> int:
    ledger = Ledger(args.ledger)
    frame = load_frame(args.frame)
    if args.frontier:
        print(frontier(ledger, frame).summary)
        print("  (run `python -m authorship frontier` for the concept-lattice edge too)")
        return 0
    if args.marginal:
        delta = marginal_contribution(args.marginal, ledger, frame)
        rest = (
            f"{delta} coherent element(s) of the picture rest on it"
            if delta > 0
            else "no coherent element rests on it (carried by others / contested / absent)"
        )
        print(f"marginal of '{args.marginal}': {rest}")
        return 0
    print(assess_truth(ledger, frame).summary)
    return 0


def _need_ids(ids: list[str], n: int, op: str) -> None:
    if len(ids) < n:
        raise ValueError(f"`concept {op}` needs at least {n} unit id(s); got {len(ids)}")


def cmd_concept(args: argparse.Namespace) -> int:
    op, ids, path = args.op, args.ids, args.units_path

    # `check` reads the raw map so it can REPORT a malformed order rather than
    # refuse to build on it - surfacing cycles/dangling edges, never resolving them.
    if op == "check":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        issues = validate_units(raw)
        if issues:
            print(f"concept map '{path}': the prerequisite order is NOT well-defined")
            for i in issues:
                print(f"  - {i}")
            return 1
        print(f"concept map '{path}': sound DAG - {len(raw.get('units', []))} unit(s), "
              f"no cycles or dangling edges")
        return 0

    alg = load_units(path)   # raises a clean error on a malformed map (caught by main)

    if op == "list":
        for uid in alg.learning_order(list(alg.units)):     # in prerequisite order
            u = alg.units[uid]
            reqs = ", ".join(u.requires) if u.requires else "-"
            print(f"  {uid:<20} {u.name}   <- {reqs}")
        print(f"{len(alg.units)} unit(s) in domain '{alg.domain}'")
        return 0
    if op == "closure":
        _need_ids(ids, 1, op)
        c = alg.unit(ids[0])
        print(f"closure of '{ids[0]}': {c.summary}")
        print("  learn in order: " + " -> ".join(c.order))
        return 0
    if op == "combine":
        _need_ids(ids, 1, op)
        c = alg.combine(*ids)
        print(f"combine {ids} (join - rests on the union of both): {c.summary}")
        print(f"  headline concept(s): {c.tip}")
        print("  learn in order: " + " -> ".join(c.order))
        return 0
    if op == "common":
        _need_ids(ids, 2, op)
        c = alg.common(*ids)
        print(f"common {ids} (meet - the shared foundation): {c.summary}")
        print(f"  rests on, in common, up to: {c.tip}")
        return 0
    if op == "order":
        _need_ids(ids, 2, op)
        a, b = ids[0], ids[1]
        if alg.precedes(a, b):
            print(f"'{a}' precedes '{b}': it is a prerequisite of it (learning '{b}' entails '{a}')")
        elif alg.precedes(b, a):
            print(f"'{b}' precedes '{a}': it is a prerequisite of it (learning '{a}' entails '{b}')")
        else:
            print(f"'{a}' and '{b}' are independent: neither is a prerequisite of the other")
        return 0
    if op == "depth":
        # Place the IDEA on the prerequisite depth scale (never a person).
        if not ids:
            print(f"depth scale of '{alg.domain}' (rank = layers of prerequisites beneath):")
            for uid, r in alg.ranked():
                print(f"  {r:>2}  {uid:<20} {alg.units[uid].name}")
            return 0
        for uid in ids:
            d = alg.depth(uid)
            c = alg.unit(uid)
            print(f"'{uid}' sits at depth {d} on the prerequisite scale "
                  f"(rests on {len(c.units) - 1} unit(s) across {d} layer(s))")
            print("  learn in order: " + " -> ".join(c.order))
        return 0
    raise ValueError(f"unknown concept operation: {op!r}")


def cmd_status(args: argparse.Namespace) -> int:
    ledger = Ledger(args.ledger)
    sig = compute_signal(ledger, repo=args.repo)
    chain = ledger.verify()
    sweep = resweep(ledger)
    disputed = sorted(disputed_ids(ledger))
    coh = corpus_coherence(ledger)
    sc = verify_self()

    print("== authorship status ==")
    print(f"  signal:     {sig.verdict}")
    print(f"  selfcheck:  {'OK' if sc.ok else sc.summary}")
    print(f"  chain:      {'OK' if chain.ok else 'BROKEN - ' + chain.reason}"
          f"  ({chain.signed}/{chain.n_records} signed)")
    print(f"  standing:   {sweep.summary}")
    if disputed:
        print(f"  disputed:   {disputed}")
    sv = stream_view(ledger)
    print(f"  streams:    human x{len(sv.human)}, mirror x{len(sv.mirror)}, "
          f"collab x{len(sv.collaboration)}; parallelism {sv.parallelism:.2f}")
    print(f"  coherence:  {coh.coherence:.2f} "
          f"({coh.largest_web}/{coh.pieces} in one web; {coh.components} component(s))"
          + (f"; islands {coh.isolated}" if coh.isolated else ""))
    if Path(args.frame).exists():
        t = assess_truth(ledger, load_frame(args.frame))
        print(f"  truth:      picture {t.picture}, coherence {t.coherence:.2f}, "
              f"connected {t.connectedness:.2f}")
    elems = elements(ledger)
    if elems:
        pipeline = _pipeline()
        checks = {e: check_journey(ledger, e, pipeline) for e in elems}
        flagged = [e for e, c in checks.items() if not c.ok or c.unknown]
        line = f"  transcripts: {len(elems)} element(s) with journeys"
        if flagged:
            line += f"; pipeline notes on {flagged}"
        print(line)
    print(f"  records:    {len(ledger.records)}")
    return 0 if sig.value else 1


def cmd_cert(args: argparse.Namespace) -> int:
    cert = build_certificate(Ledger(args.ledger), args.record)
    blob = json.dumps(cert, indent=2)
    if args.out:
        Path(args.out).write_text(blob + "\n", encoding="utf-8")
        print(f"wrote certificate for '{args.record}' to {args.out}")
    else:
        print(blob)
    return 0


def cmd_verify_cert(args: argparse.Namespace) -> int:
    cert = json.loads(Path(args.cert).read_text())
    content = Path(args.content).read_bytes() if args.content else None
    result = verify_certificate(cert, content=content, expected_public_key=args.pubkey)
    print(result.summary)
    return 0 if result.ok else 1


def cmd_find(args: argparse.Namespace) -> int:
    recs = query_records(
        Ledger(args.ledger), author=args.author, source=args.source, kind=args.kind,
        info_type=args.type, element=args.element, license=args.license,
        signed=(True if args.signed else (False if args.unsigned else None)),
        id_contains=args.id_contains,
    )
    for r in recs:
        sig = "signed" if r.author_signature else "-"
        print(f"  {r.id}  [{r.kind}/{r.info_type or '?'}]  {r.source}  {r.author}  {sig}  {r.title}")
    print(f"{len(recs)} match(es)")
    return 0


def cmd_federate(args: argparse.Namespace) -> int:
    diff = federate(Ledger(args.ledger), Ledger(args.remote))
    print(diff.summary)
    return 1 if diff.contested else 0


def cmd_trace(args: argparse.Namespace) -> int:
    print(lineage_trace(Ledger(args.ledger), args.record).summary)
    return 0


def cmd_streams(args: argparse.Namespace) -> int:
    print(stream_view(Ledger(args.ledger)).summary)
    return 0


def cmd_whoami(args: argparse.Namespace) -> int:
    identity = Identity.read(args.root)
    if identity is None:
        print(f"no {IDENTITY_FILE} found - no identity bound yet")
        return 1
    print(identity.summary)
    v = verify_identity(Ledger(args.ledger), args.root)
    print("  " + v.summary)
    for k in identity.keys:
        tier, why = effective_tier(identity, k.fingerprint, root_ratified=v.root_ratified)
        print(f"  -> {tier}: {k.fmt}:{k.fingerprint}\n       {why}")
    return 0 if v.ok else 1


def cmd_ratify(args: argparse.Namespace) -> int:
    identity = Identity.read(args.root)
    if identity is None:
        print(f"no {IDENTITY_FILE} found - nothing to ratify")
        return 1
    ledger = Ledger(args.ledger)
    signer = Signer.load(args.key)
    rec = ratify(
        ledger, identity,
        root_signer=signer,
        author=args.author,
        root=args.root,
        delegates=_parents(args.delegate) or None,
    )
    write_manifest(ledger, args.manifest)   # keep the published record current
    print(f"ratified {rec.id}: root-signed at {rec.recorded_at}; manifest refreshed")
    print("  " + verify_identity(ledger, args.root).summary)
    return 0


def cmd_corroborate(args: argparse.Namespace) -> int:
    # the system's own read on whether a work is consistent with an identity's
    # corpus - a proxy for attribution, descriptive and never a gate
    result = corroborate_identity(_read(args.file), Ledger(args.ledger), args.id, root=args.root)
    print(result.verdict)
    if result.closest_id:
        print(f"  closest work: {result.closest_id}  (corpus of {result.corpus_size})")
    return 0


def cmd_gauge(args: argparse.Namespace) -> int:
    ledger = Ledger(args.ledger)
    text = _read(args.file)
    g = gauge_input(text, ledger, noise_threshold=args.threshold)
    print(g.summary)
    print("  " + locate_in_streams(text, ledger).summary.replace("\n", "\n  "))
    return 0 if g.is_signal else 1


def cmd_ots_stamp(args: argparse.Namespace) -> int:
    ledger = Ledger(args.ledger)
    result = stamp_head(ledger, out=args.out, timeout=args.timeout)
    print(result.summary)
    if result.ok:
        print(f"  proof written to {args.out}; anchor records as: ots:{args.out}")
        print("  re-stamp later or run `ots upgrade` (opentimestamps client) for the Bitcoin attestation")
    return 0 if result.ok else 1


def cmd_attest_session(args: argparse.Namespace) -> int:
    from .sessions import attest, verify_attestation, append_session
    signer = Signer.load(args.key) if args.key else None
    att = attest(
        account=args.account,
        session_ref=args.session,
        email=args.email,
        issuer=args.issuer,
        identity=args.identity,
        key_fingerprint=args.key_fp,
        ttl_seconds=args.ttl,
        signer=signer,
    )
    att.write(args.out)
    append_session(att, args.log)        # roll this session into the constellation
    print(f"wrote session attestation to {args.out}; anchor records as: session:{args.out}")
    print(f"  logged to the constellation: {args.log}")
    print("  " + verify_attestation(att).detail)
    return 0


def cmd_constellation(args: argparse.Namespace) -> int:
    from .sessions import load_sessions
    identity = Identity.read(args.root)
    if identity is None:
        print(f"no {IDENTITY_FILE} found - no identity to gather a constellation for")
        return 1
    print(constellation(identity, load_sessions(args.log)).summary)
    return 0


def cmd_did(args: argparse.Namespace) -> int:
    from .did import did_document, did_key
    from pathlib import Path as _Path
    identity = Identity.read(args.root)
    if identity is None:
        print(f"no {IDENTITY_FILE} found - mint an identity first")
        return 1
    key_path = _Path(args.root) / args.key if not _Path(args.key).is_absolute() else _Path(args.key)
    if not key_path.exists():
        print(f"no Ed25519 key at {key_path} - run `python -m authorship keygen` to mint a did:key")
        return 1
    pub = Signer.load(key_path).public_key_hex
    print(f"did: {did_key(pub)}")
    print(json.dumps(did_document(identity, pub), indent=2))
    return 0


def cmd_verify_commit(args: argparse.Namespace) -> int:
    import subprocess
    identity = Identity.read(args.root)
    if identity is None:
        print(f"no {IDENTITY_FILE} found - no identity to verify a commit against")
        return 1
    fmt = "%H%n%G?%n%GF%n%ce"
    r = subprocess.run(
        ["git", "-C", args.repo, "show", "-s", f"--format={fmt}", args.commit],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        print(f"error: cannot read commit {args.commit}: {r.stderr.strip()}")
        return 1
    lines = r.stdout.splitlines()
    sha = lines[0] if lines else ""
    sig_status = lines[1] if len(lines) > 1 else "N"
    fpr = lines[2].strip() if len(lines) > 2 and lines[2].strip() else None
    email = lines[3].strip() if len(lines) > 3 and lines[3].strip() else None
    root_ratified = verify_identity(Ledger(args.ledger), args.root).root_ratified
    cv = classify_commit(
        identity, commit=sha, sig_status=sig_status,
        signing_fingerprint=fpr, committer_email=email, root_ratified=root_ratified,
    )
    print(cv.summary)
    return 0


def cmd_anchor(args: argparse.Namespace) -> int:
    statuses = verify_ledger_anchors(Ledger(args.ledger), repo=args.repo)
    if not statuses:
        print("no external anchors on file")
        return 0
    mark = {True: "✓", False: "✗", None: "?"}
    bad = 0
    for rid, s in statuses:
        print(f"  {mark[s.resolved]} {rid}: {s.anchor}  ->  {s.timestamp or s.detail}")
        if s.resolved is False:
            bad += 1
    print(f"{len(statuses)} anchor(s), {bad} broken")
    return 1 if bad else 0


def cmd_verify(args: argparse.Namespace) -> int:
    ledger = Ledger(args.ledger)
    expected = None
    if args.key:
        expected = Signer.load(args.key).public_key_hex
    elif args.pubkey:
        expected = args.pubkey
    v = ledger.verify(expected_public_key=expected)
    stamp = datetime.now(timezone.utc).isoformat()
    sig_note = f"{v.signed}/{v.n_records} signed"
    if expected:
        sig_note += " (pinned to your public key)"
    if v.ok:
        print(f"ledger OK: {v.n_records} record(s), chain intact, {sig_note} (checked {stamp})")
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
    im.add_argument("--type", help="information type (medium): code/image/message/data/... (auto if omitted)")
    im.add_argument("--source", default=SOURCE_AUTHOR, help="author / mirror / collaboration / external")
    im.add_argument("--actor", help="the producing agent (e.g. a model name)")
    im.add_argument("--parents", help="comma-separated ids this reflects (lineage)")
    im.add_argument("--license", help="rights: e.g. CC-BY-4.0 / MIT / proprietary")
    im.add_argument("--created", help="author-claimed creation date (unverified)")
    im.add_argument("--anchor", help="external timestamp anchor (git SHA / TSA / URL)")
    im.add_argument("--sign", action="store_true", help=f"sign with the key at {DEFAULT_KEY}")
    im.add_argument("--key", help="sign with the private key at this path")
    im.add_argument("--accrue", action="store_true", help="auto-snapshot affected pieces' alignment")
    im.set_defaults(func=cmd_imprint)

    kg = sub.add_parser("keygen", help="create a private identity key for signing")
    kg.add_argument("--out", default=DEFAULT_KEY)
    kg.add_argument("--force", action="store_true", help="overwrite an existing key")
    kg.set_defaults(func=cmd_keygen)

    rc = sub.add_parser("recognise", help="similarity-only attribution to an author")
    rc.add_argument("file")
    rc.add_argument("--threshold", type=float, default=RECOGNITION_THRESHOLD)
    rc.add_argument("-v", "--verbose", action="store_true")
    rc.set_defaults(func=cmd_recognise)

    dv = sub.add_parser("derive", help="imprint new work built on cleared parents")
    dv.add_argument("file")
    dv.add_argument("--author", required=True)
    dv.add_argument("--title")
    dv.add_argument("--id")
    dv.add_argument("--parents", required=True, help="comma-separated parent ids (required)")
    dv.add_argument("--source", default="collaboration")
    dv.add_argument("--actor")
    dv.add_argument("--license", help="may only tighten the composed parent license")
    dv.add_argument("--sign", action="store_true")
    dv.add_argument("--key")
    dv.add_argument("--accrue", action="store_true", help="auto-snapshot affected pieces' alignment")
    dv.set_defaults(func=cmd_derive)

    tc = sub.add_parser("transcribe", help="snapshot an element at one stage of its journey")
    tc.add_argument("file")
    tc.add_argument("--element", required=True, help="the logical element being transcribed")
    tc.add_argument("--stage", required=True, help="entry / input / read / output / code / ...")
    tc.add_argument("--author", required=True)
    tc.add_argument("--type", help="information type (auto-detected if omitted)")
    tc.add_argument("--sign", action="store_true")
    tc.add_argument("--key")
    tc.add_argument("--accrue", action="store_true")
    tc.set_defaults(func=cmd_transcribe)

    jy = sub.add_parser("journey", help="show an element's transcription path")
    jy.add_argument("element")
    jy.set_defaults(func=cmd_journey)

    at = sub.add_parser("attribute", help="where from / who is the source / is it new")
    at.add_argument("file")
    at.set_defaults(func=cmd_attribute)

    mf = sub.add_parser("manifest", help="render a publishable priority manifest")
    mf.add_argument("--out", help="write to this path instead of stdout")
    mf.set_defaults(func=cmd_manifest)

    rt = sub.add_parser("retract", help="append a retraction against a record")
    rt.add_argument("target", help="id of the record to retract")
    rt.add_argument("--author", required=True)
    rt.add_argument("--reason", required=True)
    rt.add_argument("--sign", action="store_true")
    rt.add_argument("--key")
    rt.add_argument("--accrue", action="store_true", help="auto-snapshot affected pieces' alignment")
    rt.set_defaults(func=cmd_retract)

    dp = sub.add_parser("dispute", help="declare a contradiction between two pieces")
    dp.add_argument("a", help="first record id")
    dp.add_argument("b", help="second record id")
    dp.add_argument("--author", required=True)
    dp.add_argument("--reason", required=True)
    dp.add_argument("--sign", action="store_true")
    dp.add_argument("--key")
    dp.add_argument("--accrue", action="store_true")
    dp.set_defaults(func=cmd_dispute)

    rs = sub.add_parser("resweep", help="show retracted + lineage-tainted records")
    rs.set_defaults(func=cmd_resweep)

    au = sub.add_parser("audit", help="one-call: chain + signatures + standing + manifest")
    au.add_argument("--manifest", default="MANIFEST.md")
    au.add_argument("--key", help="pin signatures to the identity in this key file")
    au.add_argument("--pubkey", help="pin signatures to this public key (hex)")
    au.set_defaults(func=cmd_audit)

    gt = sub.add_parser("gates", help="the load-bearing integrity questions, one verdict each")
    gt.add_argument("--repo", default=".", help="git repo to resolve git: anchors against")
    gt.add_argument("--manifest", default="MANIFEST.md")
    gt.add_argument("--key", help="pin signatures to the identity in this key file")
    gt.add_argument("--pubkey", help="pin signatures to this public key (hex)")
    gt.add_argument("-v", "--verbose", action="store_true",
                    help="also print what each gate proves and the gap it leaves")
    gt.set_defaults(func=cmd_gates)

    qn = sub.add_parser("questions",
                        help="sort the integrity questions: signal (in-bounds) vs noise (out of bounds)")
    qn.add_argument("--signal", action="store_true", help="only the in-bounds (signal) questions")
    qn.add_argument("--noise", action="store_true", help="only the out-of-bounds (noise) questions")
    qn.set_defaults(func=cmd_questions)

    ses = sub.add_parser("attest-session", help="record the cloud stream's account-attestation as a session: anchor")
    ses.add_argument("--account", required=True, help="e.g. github:you")
    ses.add_argument("--session", required=True, help="opaque session id / URL")
    ses.add_argument("--email", help="verified account email")
    ses.add_argument("--issuer", help="the platform/agent attesting the session")
    ses.add_argument("--identity", help="the unified identifier this session rolls up to (e.g. identity:you)")
    ses.add_argument("--key-fp", dest="key_fp", help="fingerprint of the unified web-session (cloud) key")
    ses.add_argument("--key", help="sign the attestation with the issuer key at this path")
    ses.add_argument("--ttl", type=int, help="seconds until the attestation expires (freshness vs replay)")
    ses.add_argument("--out", default="authorship_session.json")
    ses.add_argument("--log", default="authorship_sessions.jsonl", help="constellation log to append to")
    ses.set_defaults(func=cmd_attest_session)

    cn = sub.add_parser("constellation", help="all web sessions that roll up to one unified identifier + cloud key")
    cn.add_argument("--root", default=".", help="directory holding authorship_identity.json")
    cn.add_argument("--log", default="authorship_sessions.jsonl", help="constellation session log")
    cn.set_defaults(func=cmd_constellation)

    vc2 = sub.add_parser("verify-commit", help="check a git commit's signature against your identity (which stream signed it?)")
    vc2.add_argument("commit", nargs="?", default="HEAD", help="commit ref (default HEAD)")
    vc2.add_argument("--repo", default=".", help="git repo to read the commit from")
    vc2.add_argument("--root", default=".", help="directory holding authorship_identity.json")
    vc2.set_defaults(func=cmd_verify_commit)

    dd = sub.add_parser("did", help="express the identity as a did:key + DID Document (W3C interop)")
    dd.add_argument("--root", default=".", help="directory holding authorship_identity.json")
    dd.add_argument("--key", default=DEFAULT_KEY, help=f"Ed25519 key to derive the did:key from (default {DEFAULT_KEY})")
    dd.set_defaults(func=cmd_did)

    an = sub.add_parser("anchor", help="verify each record's external anchor (git today)")
    an.add_argument("--repo", default=".", help="git repo to resolve git: anchors against")
    an.set_defaults(func=cmd_anchor)

    ot = sub.add_parser("ots-stamp", help="anchor the chain head to Bitcoin time via OpenTimestamps")
    ot.add_argument("--out", default="MANIFEST.ots", help="where to write the pending proof")
    ot.add_argument("--timeout", type=float, default=10.0)
    ot.set_defaults(func=cmd_ots_stamp)

    ct = sub.add_parser("cert", help="export a portable certificate for one record")
    ct.add_argument("record", help="record id to certify")
    ct.add_argument("--out", help="write to this path instead of stdout")
    ct.set_defaults(func=cmd_cert)

    vc = sub.add_parser("verify-cert", help="verify a certificate on its own")
    vc.add_argument("cert", help="path to the certificate JSON")
    vc.add_argument("--content", help="the artifact's file, to check it matches the cert hash")
    vc.add_argument("--pubkey", help="pin the signature to this public key (hex)")
    vc.set_defaults(func=cmd_verify_cert)

    st = sub.add_parser("status", help="one screen: signal + chain + standing + disputes + coherence + truth")
    st.add_argument("--repo", default=".")
    st.add_argument("--frame", default="truth_frame.json")
    st.set_defaults(func=cmd_status)

    tr2 = sub.add_parser("trace", help="follow a record's thread: ancestors + descendants")
    tr2.add_argument("record")
    tr2.set_defaults(func=cmd_trace)

    fd = sub.add_parser("find", help="filter records by author/source/kind/type/...")
    fd.add_argument("--author")
    fd.add_argument("--source")
    fd.add_argument("--kind")
    fd.add_argument("--type", help="information type (medium)")
    fd.add_argument("--element")
    fd.add_argument("--license")
    fd.add_argument("--signed", action="store_true")
    fd.add_argument("--unsigned", action="store_true")
    fd.add_argument("--id-contains", dest="id_contains")
    fd.set_defaults(func=cmd_find)

    fe = sub.add_parser("federate", help="compare this ledger to another's (shared / contested)")
    fe.add_argument("remote", help="path to the other party's ledger JSONL")
    fe.set_defaults(func=cmd_federate)

    sm = sub.add_parser("streams", help="human vs mirror streams + their parallelism")
    sm.set_defaults(func=cmd_streams)

    wi = sub.add_parser("whoami", help="show the identity bound to your keys (computer + cloud streams)")
    wi.add_argument("--root", default=".", help="directory holding authorship_identity.json")
    wi.set_defaults(func=cmd_whoami)

    ra = sub.add_parser("ratify", help="root-sign your identity to authorise its delegated (cloud) keys")
    ra.add_argument("--root", default=".", help="directory holding authorship_identity.json")
    ra.add_argument("--key", default=DEFAULT_KEY, help=f"your root private key (default {DEFAULT_KEY})")
    ra.add_argument("--author", help="owner name (defaults to the identity's first name)")
    ra.add_argument("--delegate", help="comma-separated delegate fingerprints (default: all)")
    ra.add_argument("--manifest", default="MANIFEST.md", help="manifest to refresh after ratifying")
    ra.set_defaults(func=cmd_ratify)

    cb = sub.add_parser("corroborate", help="the system's own read: does this work resemble an identity's corpus? (a proxy)")
    cb.add_argument("file")
    cb.add_argument("--id", help="identity id (defaults to the on-disk binding)")
    cb.add_argument("--root", default=".", help="directory holding authorship_identity.json")
    cb.set_defaults(func=cmd_corroborate)

    ga = sub.add_parser("gauge", help="gauge an input: new? purpose? coherent? signal vs noise")
    ga.add_argument("file")
    ga.add_argument("--threshold", type=float, default=NOISE_THRESHOLD)
    ga.set_defaults(func=cmd_gauge)

    it = sub.add_parser("init", help="drop-in: author-stamp this environment")
    it.add_argument("--root", default=".")
    it.add_argument("--author", required=True, help="who owns this environment's record")
    it.add_argument("--license", help="default license for stamped files")
    it.add_argument("--source", default=SOURCE_AUTHOR)
    it.add_argument("--hook", action="store_true", help="install a git pre-commit auto-bookkeeper")
    it.add_argument("--sign", action="store_true")
    it.add_argument("--key")
    it.set_defaults(func=cmd_init)

    bk = sub.add_parser("bookkeep", help="imprint new/changed files + refresh manifest")
    bk.add_argument("--root", default=".")
    bk.add_argument("--sign", action="store_true")
    bk.add_argument("--key")
    bk.set_defaults(func=cmd_bookkeep)

    sc = sub.add_parser("selfcheck", help="verify the framework's own code is untampered")
    sc.set_defaults(func=cmd_selfcheck)

    sg = sub.add_parser("signal", help="signal = alignment(integrity) x direction(truth)")
    sg.add_argument("--repo", default=".")
    sg.set_defaults(func=cmd_signal)

    al = sub.add_parser("align", help="alignment = purpose x truth for a file vs the corpus")
    al.add_argument("file")
    al.set_defaults(func=cmd_align)

    ac = sub.add_parser("accrue", help="record/show a piece's alignment as it accrues over time")
    ac.add_argument("record", help="record id to measure")
    ac.add_argument("--log", default="alignment_log.jsonl")
    ac.add_argument("--history", action="store_true", help="show the recorded series instead of snapshotting")
    ac.set_defaults(func=cmd_accrue)

    co = sub.add_parser("coherence", help="corpus coherence: how much hangs together as one web")
    co.set_defaults(func=cmd_coherence)

    tr = sub.add_parser("truth", help="truth as coherence of an authored frame")
    tr.add_argument("--frame", default="truth_frame.json")
    tr.add_argument("--marginal", help="record id: how much closer to 1 this piece gets us")
    tr.add_argument("--frontier", action="store_true",
                    help="show the open edge: unplaced elements the coherent web reaches toward")
    tr.set_defaults(func=cmd_truth)

    ft = sub.add_parser(
        "frontier",
        help="the open edge: unplaced picture elements + the concept lattice's tips",
    )
    ft.add_argument("--frame", default="truth_frame.json")
    ft.add_argument("--units", default="concept_units.json",
                    help="the concept-unit map whose outer rim (by depth) to show")
    ft.set_defaults(func=cmd_frontier)

    cp = sub.add_parser(
        "concept",
        help="algebra of concept units: combine/common/order over a prerequisite map",
    )
    cp.add_argument(
        "op",
        choices=["list", "closure", "combine", "common", "order", "depth", "check"],
        help="list | closure <u> | combine <u..> | common <u u..> | order <a b> | depth [u..] | check",
    )
    cp.add_argument("ids", nargs="*", help="concept unit id(s) the operation acts on")
    cp.add_argument("--units", dest="units_path", default="concept_units.json",
                    help="path to the concept-unit map (the authored prerequisite order)")
    cp.set_defaults(func=cmd_concept)

    vf = sub.add_parser("verify", help="check the chain is untampered and signatures valid")
    vf.add_argument("--key", help="pin signatures to the identity in this key file")
    vf.add_argument("--pubkey", help="pin signatures to this public key (hex)")
    vf.set_defaults(func=cmd_verify)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, KeyError, OSError) as exc:
        # Clean message for user-facing errors (bad input, missing record/file,
        # malformed JSON/cert, unreadable bytes) instead of a raw traceback.
        # ValueError covers JSONDecodeError and UnicodeDecodeError.
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
