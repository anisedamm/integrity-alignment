"""Authorship: an active recorder that protects "this was mine first".

It answers four questions about any piece of information, and keeps the answers
in a tamper-evident, timestamped, openly-publishable record:

    Is this mine (and mine first)?  -> hash-chained ledger + published manifest
    Where did it come from?         -> lineage (parents) + recogniser match
    Who is the source?              -> the source axis: author vs *mirror* vs ...
    Is it new information?          -> novelty against your own imprinted corpus

The spine is the integrity pipeline's thesis - *a check is a proxy, not a
proof* - applied to authorship: integrity (a content hash) is proof; recognition
(a similarity) and source (an attestation) are proxies; a timestamp is proof
only as far as its external anchor. The framework's discipline is to never let
the proxy wear the proof's clothes. See docs/authorship-flow.md and
docs/build-flow.md.
"""

from .fingerprint import Fingerprint, fingerprint, fingerprint_bytes, jaccard, normalize, shingles
from .ledger import AuthorshipRecord, ChainVerification, Ledger, IDENTITY_KIND
from .recognise import (
    Attribution,
    Recogniser,
    RecognitionResult,
    RECOGNITION_THRESHOLD,
)
from .provenance import (
    SOURCE_AUTHOR,
    SOURCE_MIRROR,
    SOURCE_COLLABORATION,
    SOURCE_EXTERNAL,
    VALID_SOURCES,
    is_original,
    integrity_warnings,
)
from .novelty import (
    NoveltyAssessment,
    assess_novelty,
    RESTATEMENT_THRESHOLD,
)
from .imprint import Imprinter, ImprintReceipt, ProvenanceAnswer
from .manifest import build_manifest, write_manifest
from .revocation import (
    resweep,
    retracted_ids,
    disputed_ids,
    ResweepReport,
    RETRACTION_KIND,
    CONTRADICTION_KIND,
)
from .audit import audit_ledger, LedgerAudit
from .gates import run_gates, GateReport, GateResult
from .questions import sort_questions, QuestionSort, Question, QUESTIONS, SIGNAL, NOISE
from .anchors import (
    verify_anchor,
    verify_ledger_anchors,
    parse_anchor,
    git_head,
    AnchorStatus,
)
from .config import Config
from .selfcheck import verify_self, compute_self_fingerprint, write_self_manifest, SelfCheckResult
from .signal import compute_signal, Signal
from .alignment import (
    compute_alignment,
    alignment_of,
    corroboration_strength,
    Alignment,
    CORROBORATION_TARGET,
    TRUTH_EXISTS_FLOOR,
)
from .provenance import corroboration_voice
from .accrual import snapshot, history, trend, measure, AccrualPoint
from .truth import (
    assess_truth,
    marginal_contribution,
    frontier,
    load_frame,
    held_record_ids,
    TruthState,
    Frontier,
    FrontierElement,
)
from .coherence import corpus_coherence, CorpusCoherence
from .mediatype import detect_info_type, KNOWN_INFO_TYPES
from .certificate import build_certificate, verify_certificate, CertVerification, CERT_FORMAT
from .streams import stream_view, locate_in_streams, StreamView, StreamGauge
from .intent import gauge_input, Gauge, NOISE_THRESHOLD
from .lineage import lineage_trace, LineageTrace
from .query import query_records
from .federation import federate, FederationDiff, SharedItem
from .otstamp import stamp_digest, stamp_head, write_proof, StampResult, DEFAULT_CALENDARS
from .sessions import (
    SessionAttestation,
    SessionVerification,
    attest,
    verify_attestation,
    append_session,
    load_sessions,
    SESSION_FILE,
    SESSIONS_LOG,
)
from .did import (
    did_key,
    did_key_to_public,
    did_document,
    issue_credential,
    verify_credential,
    b58encode,
    b58decode,
)
from .transcript import (
    journey,
    journey_summary,
    check_journey,
    elements,
    JourneyStep,
    JourneyCheck,
    STAGES,
)
from .init import init_environment, bookkeep, install_precommit_hook, InitReport
from .signing import Signer, verify_signature, SIG_ALG
from .identity import (
    Identity,
    Key,
    record_identity,
    verify_identity,
    classify_key,
    effective_tier,
    classify_commit,
    ratify,
    corroborate_identity,
    unified_session_key,
    constellation,
    IdentityVerification,
    IdentityCorroboration,
    CommitVerification,
    Constellation,
    ConstellationMember,
    CORROBORATED,
    WEAK,
    UNCORROBORATED,
    TIER_KEY_VERIFIED,
    TIER_DELEGATED,
    TIER_PROPOSED,
    TIER_UNATTESTED,
    TIER_BROKEN,
    IDENTITY_FILE,
    ROLE_ROOT,
    ROLE_DELEGATED,
    STREAM_COMPUTER,
    STREAM_CLOUD,
)
from .licenses import (
    compose_license,
    normalize_license,
    is_known,
    at_least_as_restrictive,
    SHARE_ALIKE,
)
from .algebra import (
    ConceptUnit,
    Concept,
    ConceptAlgebra,
    load_units,
    from_mapping,
    validate_units,
)

__all__ = [
    # fingerprinting
    "Fingerprint",
    "fingerprint",
    "fingerprint_bytes",
    "jaccard",
    "normalize",
    "shingles",
    # ledger
    "AuthorshipRecord",
    "ChainVerification",
    "Ledger",
    # recognition
    "Attribution",
    "Recogniser",
    "RecognitionResult",
    "RECOGNITION_THRESHOLD",
    # provenance (author vs mirror)
    "SOURCE_AUTHOR",
    "SOURCE_MIRROR",
    "SOURCE_COLLABORATION",
    "SOURCE_EXTERNAL",
    "VALID_SOURCES",
    "is_original",
    "integrity_warnings",
    # novelty
    "NoveltyAssessment",
    "assess_novelty",
    "RESTATEMENT_THRESHOLD",
    # active recorder
    "Imprinter",
    "ImprintReceipt",
    "ProvenanceAnswer",
    # revocation + contradiction (integrity over time)
    "resweep",
    "retracted_ids",
    "disputed_ids",
    "ResweepReport",
    "RETRACTION_KIND",
    "CONTRADICTION_KIND",
    # one-call audit
    "audit_ledger",
    "LedgerAudit",
    # integrity question gates (the load-bearing questions, one verdict each)
    "run_gates",
    "GateReport",
    "GateResult",
    # sorting the integrity questions themselves: signal (in-bounds) vs noise
    "sort_questions",
    "QuestionSort",
    "Question",
    "QUESTIONS",
    "SIGNAL",
    "NOISE",
    # publication
    "build_manifest",
    "write_manifest",
    # signing (identity: prove it is yours)
    "Signer",
    "verify_signature",
    "SIG_ALG",
    # identity: bind a person to their keys across two streams (computer + cloud)
    "Identity",
    "Key",
    "record_identity",
    "verify_identity",
    "classify_key",
    "effective_tier",
    "classify_commit",
    "ratify",
    "corroborate_identity",
    "unified_session_key",
    "constellation",
    "IdentityVerification",
    "IdentityCorroboration",
    "CommitVerification",
    "Constellation",
    "ConstellationMember",
    "TIER_BROKEN",
    "CORROBORATED",
    "WEAK",
    "UNCORROBORATED",
    "IDENTITY_KIND",
    "IDENTITY_FILE",
    "ROLE_ROOT",
    "ROLE_DELEGATED",
    "STREAM_COMPUTER",
    "STREAM_CLOUD",
    "TIER_KEY_VERIFIED",
    "TIER_DELEGATED",
    "TIER_PROPOSED",
    "TIER_UNATTESTED",
    # licensing (rights: what others may do with it)
    "compose_license",
    "normalize_license",
    "is_known",
    "at_least_as_restrictive",
    "SHARE_ALIKE",
    # an algebra of concept units (composition over a prerequisite lattice)
    "ConceptUnit",
    "Concept",
    "ConceptAlgebra",
    "load_units",
    "from_mapping",
    "validate_units",
    # external anchors (verifiable real-world time)
    "verify_anchor",
    "verify_ledger_anchors",
    "parse_anchor",
    "git_head",
    "AnchorStatus",
    # open / drop-in framework
    "Config",
    "init_environment",
    "bookkeep",
    "install_precommit_hook",
    "InitReport",
    # self-integrity (the system protects itself)
    "verify_self",
    "compute_self_fingerprint",
    "write_self_manifest",
    "SelfCheckResult",
    # signal = alignment(integrity) x direction(truth)
    "compute_signal",
    "Signal",
    # alignment = purpose x truth (per-information, descriptive)
    "compute_alignment",
    "alignment_of",
    "corroboration_strength",
    "corroboration_voice",
    "Alignment",
    "CORROBORATION_TARGET",
    "TRUTH_EXISTS_FLOOR",
    # accrual (alignment rises as the corpus corroborates a piece)
    "snapshot",
    "history",
    "trend",
    "measure",
    "AccrualPoint",
    # truth as completeness (the puzzle: how close to 1)
    "assess_truth",
    "marginal_contribution",
    "frontier",
    "load_frame",
    "held_record_ids",
    "TruthState",
    "Frontier",
    "FrontierElement",
    # corpus coherence (emergent from the ledger's own threads)
    "corpus_coherence",
    "CorpusCoherence",
    # information type + transcription journey
    "detect_info_type",
    "KNOWN_INFO_TYPES",
    "journey",
    "journey_summary",
    "check_journey",
    "elements",
    "JourneyStep",
    "JourneyCheck",
    "STAGES",
    # portable single-artifact certificates
    "build_certificate",
    "verify_certificate",
    "CertVerification",
    "CERT_FORMAT",
    # two parallel streams (human vs mirror) + intent/noise gauge
    "stream_view",
    "locate_in_streams",
    "StreamView",
    "StreamGauge",
    "gauge_input",
    "Gauge",
    "NOISE_THRESHOLD",
    # lineage tracing (the thread of conclusions)
    "lineage_trace",
    "LineageTrace",
    # query + federation
    "query_records",
    "federate",
    "FederationDiff",
    "SharedItem",
    # OpenTimestamps hook (Bitcoin-anchored time, activate with network)
    "stamp_digest",
    "stamp_head",
    "write_proof",
    "StampResult",
    "DEFAULT_CALENDARS",
    # session anchors (the cloud stream's account-attestation as a witness)
    "SessionAttestation",
    "SessionVerification",
    "attest",
    "verify_attestation",
    "append_session",
    "load_sessions",
    "SESSION_FILE",
    "SESSIONS_LOG",
    # interop: DID + Verifiable Credentials (open backing for standard tooling)
    "did_key",
    "did_key_to_public",
    "did_document",
    "issue_credential",
    "verify_credential",
    "b58encode",
    "b58decode",
]
