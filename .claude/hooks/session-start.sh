#!/bin/bash
# SessionStart hook (Claude Code on the web): best-effort auto-anchor.
#
# When a web session starts, this brings any un-anchored authorship state up to
# date: it loads the authorship ledger (if present), writes the manifest, commits
# it, and OpenTimestamps-stamps it when the `ots` client + network are available.
# It is strictly best-effort - it NEVER fails the session, never makes an empty
# commit (the anchor logic handles "nothing to commit"), and cannot recurse.
#
# It also installs the project's dependencies so tests and the package work in
# the web session (the usual SessionStart purpose).
set -uo pipefail

# Web (remote) sessions only.
if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-.}" 2>/dev/null || exit 0

# Best-effort dependency setup (already-satisfied installs are fast/offline-safe;
# network-only installs fail fast and are ignored so the session still starts).
pip install -q -r requirements.txt >/dev/null 2>&1 || true
pip install -q --timeout 15 --retries 0 opentimestamps-client >/dev/null 2>&1 || true

# Best-effort anchor; reuses the project's own logic. Never errors the session.
python - <<'PY' 2>&1 || true
import os, sys
sys.path.insert(0, ".")
if not os.path.exists("authorship_ledger.json"):
    print("[anchor] no authorship_ledger.json - nothing to anchor")
else:
    try:
        from integrity_pipeline import Authorship
        report = Authorship.load("authorship_ledger.json").anchor("authorship_manifest.json")
        print("[anchor]", report.headline)
    except Exception as exc:
        print("[anchor] skipped:", type(exc).__name__, exc)
PY

exit 0
