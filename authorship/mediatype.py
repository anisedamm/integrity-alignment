"""Information type: distinguish the *medium* of an input from its role.

A record already has a `kind` (its role in the system: framework, reasoning,
derivation, retraction ...). This adds an orthogonal axis - what *form* the
information takes: code, image, audio, video, data, text, or binary. So every
input is documented as the type it is as it is transcribed through the system.

Type is detected from magic bytes first, then extension, then a UTF-8 sniff -
honest and dependency-free. Some types are semantic, not detectable from bytes
(a "message", an "email"): those are *declared*, the same attestation-not-forensics
stance the rest of the system takes. Pure standard library.
"""

from __future__ import annotations

# (magic-byte prefix, info_type) - checked in order.
_MAGIC: list[tuple[bytes, str]] = [
    (b"\x89PNG\r\n\x1a\n", "image"),
    (b"\xff\xd8\xff", "image"),
    (b"GIF87a", "image"),
    (b"GIF89a", "image"),
    (b"BM", "image"),
    (b"%PDF", "pdf"),
    (b"PK\x03\x04", "archive"),
    (b"ID3", "audio"),
    (b"OggS", "audio"),
    (b"fLaC", "audio"),
    (b"\x1a\x45\xdf\xa3", "video"),  # Matroska / WebM
]

_EXT: dict[str, set[str]] = {
    "code": {
        "py", "js", "ts", "tsx", "jsx", "c", "h", "cpp", "cc", "hpp", "cs", "java",
        "go", "rs", "rb", "php", "swift", "kt", "scala", "sh", "bash", "zsh", "sql",
        "html", "htm", "css", "scss", "r", "lua", "pl",
    },
    "data": {"json", "jsonl", "ndjson", "csv", "tsv", "yaml", "yml", "xml", "toml", "ini", "parquet"},
    "text": {"txt", "md", "markdown", "rst", "log"},
    "image": {"png", "jpg", "jpeg", "gif", "bmp", "webp", "tiff", "tif", "ico", "svg"},
    "audio": {"mp3", "wav", "flac", "ogg", "m4a", "aac"},
    "video": {"mp4", "mov", "mkv", "webm", "avi", "m4v"},
    "pdf": {"pdf"},
}
_EXT_TO_TYPE = {ext: t for t, exts in _EXT.items() for ext in exts}

# Recognised types (declared ones like "message"/"email" are allowed too).
KNOWN_INFO_TYPES = set(_EXT) | {"binary", "message", "unknown"}


def detect_info_type(name: str = "", data: bytes = b"") -> str:
    """Best-effort medium of an input from its bytes and/or filename."""
    for sig, t in _MAGIC:
        if data.startswith(sig):
            return t
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext in _EXT_TO_TYPE:
        return _EXT_TO_TYPE[ext]
    if data:
        if b"\x00" in data:          # null bytes -> not text
            return "binary"
        try:
            data.decode("utf-8")
            return "text"
        except UnicodeDecodeError:
            return "binary"
    return "unknown"
