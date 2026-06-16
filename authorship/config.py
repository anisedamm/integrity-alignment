"""Config: make the framework portable, so anyone can drop it in and be the author.

The system is meant to be an *open* backing - not tied to one person. Identity,
license defaults and what to track live in a small JSON config (`.authorship.json`,
stdlib-only) written at `init` time, so the same code authors-stamps any
environment for whoever runs it. Nothing here is hardcoded to a particular owner.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .transcript import STAGES

CONFIG_NAME = ".authorship.json"

# Sensible defaults: track source and prose, never track the bookkeeping/secrets.
DEFAULT_INCLUDE = ["**/*.py", "**/*.md", "**/*.rst", "**/*.txt", "**/*.toml", "**/*.yaml", "**/*.yml"]
DEFAULT_EXCLUDE = [
    "**/.git/**", "**/__pycache__/**", "**/.venv/**", "**/node_modules/**",
    "**/.pytest_cache/**", "*.authorship_key", ".authorship_key",
    "authorship_ledger.jsonl", "MANIFEST.md", "alignment_log.jsonl", CONFIG_NAME,
]


@dataclass
class Config:
    author: str
    default_license: str | None = None
    default_source: str = "author"
    ledger_path: str = "authorship_ledger.jsonl"
    manifest_path: str = "MANIFEST.md"
    anchor: str = "git"                       # "git" -> anchor to HEAD; "" -> none
    include: list[str] = field(default_factory=lambda: list(DEFAULT_INCLUDE))
    exclude: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUDE))
    pipeline: list[str] = field(default_factory=lambda: list(STAGES))  # transcription stages

    def save(self, root: str | Path = ".") -> Path:
        path = Path(root) / CONFIG_NAME
        path.write_text(json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8")
        return path

    @classmethod
    def load(cls, root: str | Path = ".") -> "Config":
        path = Path(root) / CONFIG_NAME
        if not path.exists():
            raise FileNotFoundError(
                f"no {CONFIG_NAME} in {root}; run `python -m authorship init` first"
            )
        data = json.loads(path.read_text())
        return cls(**data)

    @classmethod
    def exists(cls, root: str | Path = ".") -> bool:
        return (Path(root) / CONFIG_NAME).exists()
