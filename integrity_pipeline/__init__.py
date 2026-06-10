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

from .l1_integrity import gate, IntegrityResult, PROXY_THRESHOLDS
from .p1_provenance import (
    gate_provenance,
    gate_batch,
    Verdict,
    ProvenanceResult,
    BatchProvenanceReport,
    load_source_registry,
    hmac_signature,
    RefStatus,
    default_resolve_ref,
)
from .rights import load_rights_registry, make_registry_resolver
from .provenance_config import ProvenanceAuditConfig
from .p2_originality import observe_originality, OriginalityObservation
from .p3_rights_audit import (
    audit_rights,
    RightsEvent,
    RightsAlarm,
    RightsAuditReport,
)
from .provenance_store import (
    ProvenanceStore,
    StoredRecord,
    resweep,
    SweepReport,
    SweepChange,
)
from .quarantine import Quarantine, QuarantinedRecord
from .expansion import derive_provenance
from .licenses import compose_license
from .canonical import (
    canonicalize,
    content_digest,
    content_digest_multi,
    raw_digest,
    fingerprint,
    UnsupportedContentError,
)
from .governance_sweep import governance_sweep, GovernanceSweepReport
from .ledger import AttestationLedger, Attestation
from .merkle import merkle_root, inclusion_proof, verify_inclusion
from .proof import build_proof, verify_proof
from .monitor import scan_for_infringement, MonitorReport, InfringementMatch
from .authorship import Authorship
from .anchor import anchor_file, AnchorReport, tool_available
from .l2_observation import observe, Observation
from .l3_alignment import (
    audit_proxies,
    audit_alignment,
    AlignmentAlarm,
    AuditConfig,
    AuditResult,
    load_registry,
    read_registry_file,
)
from .objective import (
    recall_at_threshold,
    build_alignment_history,
    registry_target,
    registry_objective,
)
from .governance import (
    reviews_overdue,
    OverdueReview,
    registry_l1_mismatches,
    scan_registry_reviews,
    all_reviews_overdue,
)
from .pipeline import run_pipeline, PipelineReport

__all__ = [
    "gate",
    "IntegrityResult",
    "PROXY_THRESHOLDS",
    "gate_provenance",
    "gate_batch",
    "Verdict",
    "ProvenanceResult",
    "BatchProvenanceReport",
    "load_source_registry",
    "hmac_signature",
    "RefStatus",
    "default_resolve_ref",
    "load_rights_registry",
    "make_registry_resolver",
    "ProvenanceAuditConfig",
    "observe_originality",
    "OriginalityObservation",
    "audit_rights",
    "RightsEvent",
    "RightsAlarm",
    "RightsAuditReport",
    "ProvenanceStore",
    "StoredRecord",
    "resweep",
    "SweepReport",
    "SweepChange",
    "Quarantine",
    "QuarantinedRecord",
    "derive_provenance",
    "compose_license",
    "canonicalize",
    "content_digest",
    "content_digest_multi",
    "raw_digest",
    "fingerprint",
    "UnsupportedContentError",
    "governance_sweep",
    "GovernanceSweepReport",
    "AttestationLedger",
    "Attestation",
    "merkle_root",
    "inclusion_proof",
    "verify_inclusion",
    "build_proof",
    "verify_proof",
    "scan_for_infringement",
    "MonitorReport",
    "InfringementMatch",
    "Authorship",
    "anchor_file",
    "AnchorReport",
    "tool_available",
    "observe",
    "Observation",
    "audit_proxies",
    "audit_alignment",
    "AlignmentAlarm",
    "AuditConfig",
    "AuditResult",
    "load_registry",
    "read_registry_file",
    "recall_at_threshold",
    "build_alignment_history",
    "registry_target",
    "registry_objective",
    "reviews_overdue",
    "OverdueReview",
    "registry_l1_mismatches",
    "scan_registry_reviews",
    "all_reviews_overdue",
    "run_pipeline",
    "PipelineReport",
]
