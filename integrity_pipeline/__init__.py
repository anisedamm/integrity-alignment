"""A three-layer data/ML integrity pipeline with an alignment angle.

Layers
------
L1 Integrity   - fast pass/fail gates (the "commit status" of a data batch).
L2 Observation - describe the nature of the data; never judge, never block.
L3 Alignment   - treat every threshold as a proxy and watch its gap to the
                 true objective (anti-Goodhart).

The pipeline's headline output is deliberately not "% green". It is the
proxy-to-target gap from L3: the live answer to "does pass/fail still mean
what we think it means?"
"""

from .l1_integrity import gate, IntegrityResult
from .l2_observation import observe, Observation
from .l3_alignment import (
    audit_proxies,
    AlignmentAlarm,
    AuditConfig,
    load_registry,
    read_registry_file,
)
from .objective import recall_at_threshold, build_alignment_history
from .governance import reviews_overdue, OverdueReview
from .pipeline import run_pipeline, PipelineReport

__all__ = [
    "gate",
    "IntegrityResult",
    "observe",
    "Observation",
    "audit_proxies",
    "AlignmentAlarm",
    "AuditConfig",
    "load_registry",
    "read_registry_file",
    "recall_at_threshold",
    "build_alignment_history",
    "reviews_overdue",
    "OverdueReview",
    "run_pipeline",
    "PipelineReport",
]
