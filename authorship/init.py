"""Drop-in: land in any environment and author-stamp it automatically.

`init_environment` writes a portable config (whoever runs it is the author),
scans the project, and imprints every tracked file into a fresh ledger with a
git anchor and a published manifest - so dropping the framework into a repo turns
it, in one command, into a tamper-evident, attributable record anyone can align
to and use as evidence.

`bookkeep` is the auto-bookkeeper: re-run it (by hand, from a git hook, or in CI)
and it imprints anything new or changed since last time and refreshes the
manifest. Unchanged files are skipped, so the ledger grows only when the work
does. Both are idempotent and identity-driven by `.authorship.json`.

Pure standard library.
"""

from __future__ import annotations

import fnmatch
import stat
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from .anchors import git_head
from .config import Config
from .fingerprint import fingerprint
from .imprint import Imprinter
from .ledger import Ledger
from .manifest import write_manifest
from .mediatype import detect_info_type

_ALWAYS_SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules", ".pytest_cache"}


@dataclass
class InitReport:
    imprinted: list[str] = field(default_factory=list)   # newly recorded files
    skipped: int = 0                                      # unchanged, already on file
    config_path: str = ""
    manifest_path: str = ""

    @property
    def summary(self) -> str:
        return (
            f"imprinted {len(self.imprinted)} file(s), skipped {self.skipped} "
            f"unchanged; manifest -> {self.manifest_path}"
        )


def _excluded(rel: str, patterns: list[str]) -> bool:
    if set(PurePosixPath(rel).parts) & _ALWAYS_SKIP_DIRS:
        return True
    for pat in patterns:
        if fnmatch.fnmatch(rel, pat):
            return True
        if pat.startswith("**/") and fnmatch.fnmatch(rel, pat[3:]):
            return True
    return False


def _tracked_files(root: Path, cfg: Config) -> list[Path]:
    found: set[Path] = set()
    for pat in cfg.include:
        found.update(p for p in root.glob(pat) if p.is_file())
    out = []
    for p in sorted(found):
        rel = p.relative_to(root).as_posix()
        if not _excluded(rel, cfg.exclude):
            out.append(p)
    return out


def bookkeep(root: str | Path = ".", *, signer=None) -> InitReport:
    """Imprint new/changed tracked files and refresh the manifest (idempotent)."""
    root = Path(root)
    cfg = Config.load(root)
    ledger = Ledger(root / cfg.ledger_path)
    imprinter = Imprinter(ledger)

    anchor = None
    if cfg.anchor == "git":
        head = git_head(str(root))
        anchor = f"git:{head}" if head else None

    on_file = {(r.id, r.content_hash) for r in ledger.records}
    report = InitReport(
        config_path=str(root / ".authorship.json"),
        manifest_path=str(root / cfg.manifest_path),
    )

    for path in _tracked_files(root, cfg):
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # skip binaries / unreadable files
        rel = path.relative_to(root).as_posix()
        if (rel, fingerprint(text).content_hash) in on_file:
            report.skipped += 1
            continue
        imprinter.imprint(
            text=text,
            author=cfg.author,
            title=rel,
            artifact_id=rel,
            source=cfg.default_source,
            license=cfg.default_license,
            info_type=detect_info_type(rel, text.encode("utf-8")),
            external_anchor=anchor,
            signer=signer,
        )
        report.imprinted.append(rel)

    write_manifest(ledger, root / cfg.manifest_path)
    return report


def install_precommit_hook(root: str | Path = ".") -> Path | None:
    """Install a git pre-commit hook that bookkeeps automatically. Returns its path."""
    hooks = Path(root) / ".git" / "hooks"
    if not hooks.parent.exists():
        return None
    hooks.mkdir(parents=True, exist_ok=True)
    hook = hooks / "pre-commit"
    hook.write_text(
        "#!/bin/sh\n"
        "# Auto-bookkeeper: imprint new/changed work before each commit.\n"
        "python -m authorship bookkeep || exit 1\n"
        "git add .authorship.json authorship_ledger.jsonl MANIFEST.md 2>/dev/null\n",
        encoding="utf-8",
    )
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return hook


def init_environment(
    root: str | Path = ".",
    *,
    author: str,
    license: str | None = None,
    source: str = "author",
    install_hook: bool = False,
    signer=None,
) -> InitReport:
    """Write config if absent, stamp every tracked file, publish the manifest."""
    root = Path(root)
    if not Config.exists(root):
        Config(author=author, default_license=license, default_source=source).save(root)
    report = bookkeep(root, signer=signer)
    if install_hook:
        install_precommit_hook(root)
    return report
