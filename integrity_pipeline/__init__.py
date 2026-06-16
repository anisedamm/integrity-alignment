"""A three-layer data/ML integrity pipeline with an alignment angle.

Layers
------
L1 Integrity   - fast pass/fail gates (the "commit status" of a data batch).
L2 Observation - describe the nature of the data; never judge, never block.
L3 Alignment   - treat every threshold as a proxy and watch its gap to the
                 true objective (anti-Goodhart).

Around them, governance makes provenance act: the audit's own thresholds are
registered (not buried), the objective is computed (not stipulated), and lapsed
reviews are enforced. The objective every proxy ultimately tracks is integrity -
informational and intellectual.

The pipeline's headline output is deliberately not "% green". It is the
proxy-to-target gap from L3, plus audit coverage and review health.
"""

from .l1_integrity import gate, IntegrityResult, PROXY_THRESHOLDS
from .l2_observation import observe, Observation
from .l3_alignment import (
    audit_proxies,
    AlignmentAlarm,
    AuditConfig,
    AuditResult,
    load_registry,
    load_registry_doc,
)
from .objective import recall_at_threshold, build_alignment_history
from .governance import (
    reviews_overdue,
    under_attributed,
    registry_l1_mismatches,
    ReviewLapse,
    AttributionGap,
)
from .pipeline import run_pipeline, PipelineReport

__all__ = [
    "gate",
    "IntegrityResult",
    "PROXY_THRESHOLDS",
    "observe",
    "Observation",
    "audit_proxies",
    "AlignmentAlarm",
    "AuditConfig",
    "AuditResult",
    "load_registry",
    "load_registry_doc",
    "recall_at_threshold",
    "build_alignment_history",
    "reviews_overdue",
    "under_attributed",
    "registry_l1_mismatches",
    "ReviewLapse",
    "AttributionGap",
    "run_pipeline",
    "PipelineReport",
]
