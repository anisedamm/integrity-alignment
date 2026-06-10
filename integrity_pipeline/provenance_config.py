"""Registered thresholds for the provenance layers (P2/P3).

The honesty clause again, this time for the R2/R3 thresholds. P2's similarity /
acknowledgement cut-offs and P3's event-rate / history cut-offs are authored
lines like any other; registering them in `proxy_registry.yaml` under
`provenance_audit_config` drags them out of being buried module constants and
into the open - attributed, review-bound, and (via governance) enforced - rather
than leaving the R3 regime, the one this expansion was built to add, running on
unattributed numbers.

The module defaults below are only the fallback when the registry omits a value;
`ProvenanceAuditConfig.from_registry` is what P2/P3 read when handed a config.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .l3_alignment import read_registry_file

DEFAULT_SIMILARITY_HIGH = 0.3
DEFAULT_ACK_HIGH = 0.5
DEFAULT_MAX_EVENT_RATE = 0.1
DEFAULT_MIN_HISTORY = 20


@dataclass
class ProvenanceAuditConfig:
    """P2/P3's own thresholds, loadable from the registry."""

    similarity_high: float = DEFAULT_SIMILARITY_HIGH
    ack_high: float = DEFAULT_ACK_HIGH
    max_event_rate: float = DEFAULT_MAX_EVENT_RATE
    min_history: int = DEFAULT_MIN_HISTORY

    @classmethod
    def from_data(cls, data: dict) -> "ProvenanceAuditConfig":
        cfg = (data or {}).get("provenance_audit_config") or {}

        def _val(key: str, default):
            entry = cfg.get(key)
            # A missing entry, or an explicit null value, falls back to default
            # rather than crashing float(None)/int(None).
            if isinstance(entry, dict) and entry.get("value") is not None:
                return entry["value"]
            return default

        return cls(
            similarity_high=float(_val("similarity_high", DEFAULT_SIMILARITY_HIGH)),
            ack_high=float(_val("ack_high", DEFAULT_ACK_HIGH)),
            max_event_rate=float(_val("max_event_rate", DEFAULT_MAX_EVENT_RATE)),
            min_history=int(_val("min_history", DEFAULT_MIN_HISTORY)),
        )

    @classmethod
    def from_registry(cls, path: str | Path) -> "ProvenanceAuditConfig":
        return cls.from_data(read_registry_file(path))
