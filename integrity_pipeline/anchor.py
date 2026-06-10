"""Automatic anchoring - git commit + OpenTimestamps for the WHEN pillar.

Anchoring turns a self-asserted date into a trustless one. This makes it
automatic *when the code runs*: it records a file in git (optionally signed) and
submits its hash to OpenTimestamps (Bitcoin). Each step is **best-effort and
degrades gracefully** - if git / `ots` / the network is unavailable it is
recorded as skipped, never a crash - so the same code does the right thing in any
environment that has the tools, and honestly reports what it could not do.

How "automatic" travels: the behaviour lives in THIS CODE (and, if you wire them,
a git hook or CI), not in any AI's memory. A different environment - or a
different Claude session that *executes* this code - anchors because the code
tells it to, not because an assistant "remembers". That is the more reliable
design: it works with no AI in the loop at all.

OpenTimestamps note: a fresh stamp is a *pending* calendar commitment; it becomes
Bitcoin-confirmed after a few hours, when `ots upgrade` completes the proof.
Install the client with `pip install opentimestamps-client` (provides `ots`).
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


def tool_available(name: str) -> bool:
    return shutil.which(name) is not None


def _run(cmd: list[str], cwd: str | None = None) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=120)
        return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()
    except Exception as exc:  # missing binary, timeout, etc.
        return 1, str(exc)


@dataclass
class StepResult:
    step: str
    ok: bool
    detail: str = ""


@dataclass
class AnchorReport:
    steps: list[StepResult] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return bool(self.steps) and all(s.ok for s in self.steps)

    @property
    def headline(self) -> str:
        return "; ".join(
            f"{s.step}: {'ok' if s.ok else 'skipped'} ({s.detail})" for s in self.steps
        )


def git_commit(path: str | Path, *, message: str, repo_dir: str | None = None, sign: bool = False) -> StepResult:
    """Stage and commit `path` (optionally GPG/SSH-signed). Skips if no git/repo."""
    if not tool_available("git"):
        return StepResult("git-commit", False, "git not installed - skipped")
    repo_dir = repo_dir or str(Path(path).resolve().parent)
    code, _ = _run(["git", "rev-parse", "--is-inside-work-tree"], cwd=repo_dir)
    if code != 0:
        return StepResult("git-commit", False, "not a git repository - skipped")
    _run(["git", "add", str(path)], cwd=repo_dir)
    # The `sign` flag fully controls signing, overriding any global config, so
    # behaviour is predictable regardless of the environment's git setup.
    gpg = "commit.gpgsign=true" if sign else "commit.gpgsign=false"
    cmd = ["git", "-c", gpg, "commit", "-m", message]
    if sign:
        cmd.insert(4, "-S")
    code, out = _run(cmd, cwd=repo_dir)
    if code != 0:
        # "nothing to commit" is benign (the file was unchanged).
        return StepResult("git-commit", "nothing to commit" in out, out[:200])
    code, head = _run(["git", "rev-parse", "HEAD"], cwd=repo_dir)
    return StepResult("git-commit", True, f"commit {head[:12]}" + (" (signed)" if sign else ""))


def opentimestamps_stamp(path: str | Path) -> StepResult:
    """Submit `path`'s hash to OpenTimestamps -> `path.ots`. Skips if no `ots`/net."""
    if not tool_available("ots"):
        return StepResult(
            "opentimestamps", False,
            "ots client not installed - skipped (run 'pip install opentimestamps-client' then 'ots stamp')",
        )
    code, out = _run(["ots", "stamp", str(path)])
    if code != 0:
        return StepResult("opentimestamps", False, f"stamp failed (network?): {out[:150]}")
    return StepResult("opentimestamps", True, f"{path}.ots written (pending Bitcoin confirmation; 'ots upgrade' later)")


def anchor_file(
    path: str | Path,
    *,
    message: str = "anchor",
    repo_dir: str | None = None,
    sign: bool = False,
    opentimestamps: bool = True,
) -> AnchorReport:
    """Anchor `path`: git-commit it, then OpenTimestamps-stamp it. Best-effort."""
    report = AnchorReport()
    report.steps.append(git_commit(path, message=message, repo_dir=repo_dir, sign=sign))
    if opentimestamps:
        report.steps.append(opentimestamps_stamp(path))
    return report
