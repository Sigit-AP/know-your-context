"""The token-bounded knowledge service: five audited operations (Task 4).

Task 4 of ``docs/superpowers/plans/2026-10-24-superpower-knowledge-soul.md``;
spec sections 7 (invocation/audit flow), 8 (retrieval and direct tools) and
13.1/13.2.

* Every operation — reads included — is wrapped in one durable invocation
  with a pre-allocated ``audit_event_id`` and exactly one final audit event.
  Read audits are ``knowledge_affecting=False``, so a self-auditing read never
  moves the knowledge watermark and never makes itself stale (spec 7.5/8).
* Reads linearize at invocation start (``required_knowledge_watermark``) and
  bind to the active projection manifest. A stale read triggers one
  synchronous repair and one retry; still-stale is a typed retryable error
  (spec 7.6). Read content comes from the published generation directory and
  the store only — never from the raw corpus.
* Graph snapshots and lexical indexes cache on ``(graph_content_hash,
  projection_version)`` — never ``(mtime_ns, size)`` (spec 13.1).
* Successful responses satisfy the frozen ``ceil(utf8_bytes/4)`` budget over
  the complete canonical payload; undersized budgets are typed errors and
  metadata overflow is an error, never an over-budget success (token-budget
  contract 1.0.0).

``evaluate`` is a fixed contract with an audited typed not-implemented until
Task 5 lands the scoring engine.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import random
import re
import sys
import threading
import time
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

try:  # POSIX rebuild flock; absent on non-POSIX hosts (projection.py precedent)
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX
    fcntl = None  # type: ignore[assignment]

from pydantic import ValidationError

from know_your_context import name_anchor
from know_your_context.audit import AuditLog, failure_outcome, success_outcome
from know_your_context.contracts import (
    ACCESS_ONLY_TOKEN_CAP,
    DEFAULT_MAX_TOKEN_BUDGET,
    MINIMUM_TOKEN_BUDGET,
    AffectedNode,
    AffectedResponse,
    ApplyImprovementRequest,
    ApprovalRequiredError,
    BudgetExceedsMax,
    BudgetTooSmall,
    DueReviewView,
    EvaluateRequest,
    EvaluateResponse,
    ExplainResponse,
    GodNode,
    GodNodesResponse,
    ImprovementNotFound,
    ImprovementResponse,
    InvalidProposal,
    KnowledgeError,
    LifecycleError,
    MetadataExceedsBudget,
    MixedSourceVersionsError,
    NodeNotFound,
    NodeResponse,
    NodeView,
    OperatorDecisionRequiredError,
    PathResponse,
    PrimaryRootMissing,
    ProposalResponse,
    ProposeImprovementRequest,
    QueryRequest,
    QueryResponse,
    RecommendationBlock,
    RecommendationItem,
    RegressionGateError,
    ResultNode,
    ReviewDecisionView,
    ReviewRequest,
    ReviewResponse,
    RollbackRequest,
    RollbackResponse,
    StaleProjectionUnavailable,
    SubtreeEdge,
    SubtreeResponse,
    UnknownRelearnError,
    estimated_tokens_of_payload,
    score_text,
)
from know_your_context.domain import (
    Event,
    EventKind,
    Evidence,
    Node,
    PrimaryDomain,
    canonical_json,
    quantize_score,
    storage_payload,
)
from know_your_context.events import Invocation, InvocationOutcome, WriteReceipt
from know_your_context.improvement import (
    ApprovalRecord,
    ApprovalRequired,
    ProposalValidationError,
    RegressionGateFailure,
    UnknownImprovement,
    apply_improvement,
    content_fingerprint,
    get_proposal,
    propose,
    rollback_improvement,
)
from know_your_context.improvement import UnknownNode as ImprovementUnknownNode
from know_your_context.projection import GraphProjector, ProjectorBusy, resolve_artifact_cap
from know_your_context.read_model_validator import ReadModelValidator
from know_your_context.retrieval import (
    BudgetedTraversal,
    LexicalIndex,
    PrimaryRouter,
    RankedHit,
    RelationalGraph,
    estimated_tokens,
    query_terms,
    sanitize_text,
)
from know_your_context.security import redact_text
from know_your_context.source_registry import ParserVersions, RelearnOffer, SourceKind
from know_your_context.store import PUBLISH_CAPACITY_RATIO, EventStore, PublishCapacityExceeded, StoreError

if TYPE_CHECKING:
    # Write/ops-only names (SUB-219 import floor): the read-only ``query``
    # path never needs the relearn/review/scoring/scheduler engines or the
    # auto-review machinery. Only the annotation-referenced types are listed
    # here (property return types, signatures); the runtime names resolve
    # through ``_lazy_attr`` at call time (import once on first write/ops
    # use, then cached in globals — the exact PEP 562 seam
    # :mod:`know_your_context.http_api` already uses).
    from know_your_context.relearn import (
        RelearnApproval,
        RelearnEngine,
        RelearnPreview,
        RelearnReceipt,
        RelearnStatus,
    )
    from know_your_context.review import ReviewEngine
    from know_your_context.scheduler import DueReviewScheduler
    from know_your_context.scoring import ScoreEngine

__all__ = ["InvalidPublishCapacity", "KnowledgeService"]

# ------------------------------------------------------------------ lazy seam
#
# SUB-219: the four lifecycle engines (relearn→backup, review, scoring,
# scheduler) and the auto-review write helpers used to be imported at module
# scope and eagerly constructed in ``KnowledgeService.__init__``. Measured
# (stress3 profile): the service/http_api import graph is ≈40 MB and ≈425 ms
# per fresh ``query`` process — in the 50-agent storm every process paid it.
# These names now import on first write/ops use and cache into ``globals()``;
# the no-AI runtime chain (store/contracts/retrieval/projection/audit) that a
# read verb genuinely needs is unaffected.
_LAZY_IMPORTS: dict[str, tuple[str, str | None]] = {
    "RelearnEngine": ("know_your_context.relearn", "RelearnEngine"),
    "RelearnError": ("know_your_context.relearn", "RelearnError"),
    "NoPendingRelearn": ("know_your_context.relearn", "NoPendingRelearn"),
    "OperatorDecisionRequired": ("know_your_context.relearn", "OperatorDecisionRequired"),
    "UnknownRelearn": ("know_your_context.relearn", "UnknownRelearn"),
    "MixedSourceVersions": ("know_your_context.relearn", "MixedSourceVersions"),
    "BackupUnavailable": ("know_your_context.relearn", "BackupUnavailable"),
    "ReviewEngine": ("know_your_context.review", "ReviewEngine"),
    "ReviewUnknownNode": ("know_your_context.review", "UnknownNode"),
    "DueReviewScheduler": ("know_your_context.scheduler", "DueReviewScheduler"),
    "ScoreEngine": ("know_your_context.scoring", "ScoreEngine"),
    "UnknownNodeError": ("know_your_context.scoring", "UnknownNodeError"),
    "AutoReviewRejected": ("know_your_context.autoreview", "AutoReviewRejected"),
    "AutoReviewVerdict": ("know_your_context.autoreview", "AutoReviewVerdict"),
    "compensate_node_write": ("know_your_context.autoreview", "compensate_node_write"),
    "review_node_write": ("know_your_context.autoreview", "review_node_write"),
    "scan_value": ("know_your_context.autoreview", "scan_value"),
    "manual_gates_enabled": ("know_your_context.autoreview", "manual_gates_enabled"),
    "DEFAULT_PARSER_VERSIONS": ("know_your_context.importer", "DEFAULT_PARSER_VERSIONS"),
}


def _lazy_attr(name: str) -> Any:
    """Resolve a module attribute, honouring a monkeypatched override."""
    return getattr(sys.modules[__name__], name)


def __getattr__(name: str) -> Any:
    target = _LAZY_IMPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attr = target
    module_value = importlib.import_module(module_name)
    resolved = module_value if attr is None else getattr(module_value, attr)
    globals()[name] = resolved
    return resolved


class InvalidPublishCapacity(PublishCapacityExceeded):
    """A ``publish_capacity_bytes`` override above the per-artifact cap.

    SUB48-1: an override beyond ``ARTIFACT_MAX_BYTES`` silently disarmed the
    F-3 write-side guard (live probe: ``2**20`` grew the store until every
    publish/repair failed with ``OversizedArtifactError``). Construction now
    fails closed with this typed error instead of accepting a guard ceiling
    the projection can never honor. A ``PublishCapacityExceeded`` subclass so
    the HTTP/MCP envelopes surface it through the existing StoreError path.
    """


_MAX_SNAPSHOT_CACHE = 8
# B2 (SUB-173): how long a reader waits for a *concurrent* builder before it
# reports the projection as unavailable. The projector's rebuild lock is
# non-blocking, so losing the race to the first builder used to surface as
# STALE_PROJECTION ("does not cover watermark 0") in 22.5% of post-ingest
# reads. SUB-198: the fixed budget alone was still not enough under a 50-way
# storm — the winner's rebuild, slowed by store-open/audit contention,
# outlasted even 5 s, and 49/50 reads failed while the peer demonstrably
# still held the rebuild flock. The wait is now liveness-based (see
# ``_await_concurrent_builder``): the flock is released on process death, so
# a held flock is proof the peer is alive and building — the reader rides
# out the publish with a jittered exponential backoff (dozens of waiters
# polling at the base tick would themselves add store contention), bounded
# by a hard cap that only a wedged peer can hit.
_PROJECTION_WAIT_SECONDS = 5.0
_PROJECTION_WAIT_HARD_CAP_SECONDS = 120.0
_PROJECTION_WAIT_POLL_SECONDS = 0.01
_PROJECTION_WAIT_BACKOFF_FACTOR = 2.0
_PROJECTION_WAIT_MAX_BACKOFF_SECONDS = 0.25
_MAX_PROVENANCE_ENTRIES = 32
_MAX_PROVENANCE_LENGTH = 256
_MAX_SUMMARY_LENGTH = 256

# SUB-177: the ``code_index_fallback`` lane. When the router reports
# ``no_match``/``ambiguous`` but the store holds an ingested code index
# (``ingest`` without ``--apply``), ``query`` answers from that index instead
# of returning nothing — the plain ingest → query flow then works exactly
# like ``codegraph init`` → ``query`` / ``graphify extract`` → ``query``
# (measured gap: 0/4, 0/20, 0/50, 0/50 W2 hits vs 100% for both competitors
# in stress3/results2.jsonl). The knowledge projection always wins when it
# has its own match; the fallback never fires without a code index.
_CODE_INDEX_FALLBACK_MAX_RESULTS = 16
_CODE_INDEX_FALLBACK_MAX_TOKENS = 8
_CODE_INDEX_FALLBACK_CONFIDENCE = "0.500000000000"  # lexical hit, not learning-scored
_PURPOSE_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

# Candidate ordering (module/class/function before their members; the
# extractor's `import:` bookkeeping row is not a definition at all).
# Source column: `kinds.kind` via the node's `symbols.kind` context tag.
_DEFINITION_KINDS = frozenset({"class", "function", "method", "constant", "variable", "import"})
_KIND_PRIORITY = {"class": 0, "function": 0, "method": 1, "constant": 2, "variable": 2, "import": 3}
#: Upper bound on the upward re-check that follows the binary-search trim. The
#: payload size is monotone in the result prefix except for the one-byte
#: ``truncated`` flag and the recommendation block, so a handful of steps
#: suffices and the search cost stays O(log n), never O(n).
_TRIM_VERIFY_STEPS = 4
_RECOMMENDATION_LIST_CAP = 3
_RECOMMENDATION_EXPIRY_DAYS = 30


def _redacted_content(text: str, *, max_length: int) -> str:
    """Sanitize then redact one content-derived string leaving the service.

    Defense-in-depth (residual audit wave-1, R1): the publish gate already
    fails closed on secret shapes, but every read surface additionally passes
    content text through :func:`know_your_context.security.redact_text`. Clean
    input is byte-identical (``redact_text`` only rewrites pattern matches),
    so the frozen token-budget contract is untouched for clean corpora; only
    the string payload changes, never the response structure.
    """

    return redact_text(sanitize_text(text, max_length=max_length))


class _Snapshot:
    """One validated, cached view of an active generation."""

    def __init__(
        self, manifest: dict[str, Any], nodes: dict[str, dict[str, Any]], traversal: BudgetedTraversal
    ) -> None:
        self.manifest = manifest
        self.nodes = nodes
        self.traversal = traversal
        self._router: PrimaryRouter | None = None
        self._index: LexicalIndex | None = None
        self._relational: RelationalGraph | None = None
        self._label_files: dict[str, int] | None = None

    @property
    def router(self) -> PrimaryRouter:
        if self._router is None:
            self._router = PrimaryRouter(self.nodes.values(), self.traversal.links)
        return self._router

    @property
    def index(self) -> LexicalIndex:
        if self._index is None:
            self._index = LexicalIndex.from_graph_nodes(self.nodes.values())
        return self._index

    @property
    def label_file_counts(self) -> dict[str, int]:
        """label -> number of distinct source files carrying it, built once."""
        if self._label_files is None:
            self._label_files = name_anchor.label_file_counts(self.nodes.values())
        return self._label_files

    @property
    def relational(self) -> RelationalGraph:
        """The contract-v2 relational view, cached with the snapshot."""
        if self._relational is None:
            self._relational = RelationalGraph(self.traversal.links)
        return self._relational

    @property
    def watermark(self) -> int:
        return int(self.manifest["source_knowledge_high_watermark"])

    @property
    def projection_version(self) -> str:
        return str(self.manifest["projection_version"])


def _resolve_manual_gates(manual_gates: bool | None) -> bool:
    """Disk-mode (operator decision, docs/recovery/disk-mode-autoreview.md).

    Writes land immediately and the mandatory deterministic post-write
    auto-review replaces the human approval gates;
    ``KNOW_YOUR_CONTEXT_MANUAL_GATES=1`` restores the legacy behavior.

    The env read is deferred to call time (SUB-219): ``KnowledgeService``
    stores the explicit override and resolves the default through
    :meth:`KnowledgeService._current_manual_gates` on first write, so the
    query path never imports :mod:`know_your_context.autoreview`.
    """
    return manual_gates if manual_gates is not None else _lazy_attr("manual_gates_enabled")()


def _resolve_publish_capacity(store: EventStore, override: int | None) -> tuple[int, int]:
    """The ``(capacity, artifact_cap)`` pair for the F-3 write guard.

    ``capacity`` is the largest ``log_event`` payload the service accepts; it
    must stay under the same store-derived per-artifact cap the projector
    publishes under (B1/SUB-174), otherwise an ingested corpus could be refused
    writes for a projection it can legitimately build. A caller override is
    honoured only below that ceiling — above it the guard is disarmed, so the
    override fails closed (SUB48-1).
    """
    ceiling = resolve_artifact_cap(store)
    if override is None:
        return int(ceiling * PUBLISH_CAPACITY_RATIO), ceiling
    requested = int(override)
    if requested > ceiling:
        raise InvalidPublishCapacity(
            f"publish_capacity_bytes override {requested} exceeds the per-artifact cap "
            f"{ceiling} bytes; the F-3 guard cannot protect a ceiling the "
            "projection can never publish. Lower the override or retire nodes instead."
        )
    return requested, ceiling


def _current_projection_wait(override: float | None) -> float:
    """The effective peer-publish budget: the pinned override or the module value.

    Reading ``_PROJECTION_WAIT_SECONDS`` per call (rather than at construction)
    keeps the historical test seam: a monkeypatched module constant still
    bounds the wait for services built before the patch.
    """
    return _PROJECTION_WAIT_SECONDS if override is None else override


def _resolve_projection_wait(seconds: float | None) -> float:
    """The courtesy minimum wait for a peer's publish before failing typed.

    The resolved value preserves the historical 5 s budget as the *floor*; a
    caller that knows its rebuilds are expensive can still raise it. Under
    SUB-198 the read no longer fails the moment the budget expires when a
    peer is demonstrably still building — ``_await_concurrent_builder`` keeps
    riding out the publish while the rebuild lock is held (flock releases on
    process death, so a held lock is liveness), bounded by
    ``_PROJECTION_WAIT_HARD_CAP_SECONDS``. The budget now sizes the courtesy
    poll window, not the hard failure cliff.
    """
    resolved = _PROJECTION_WAIT_SECONDS if seconds is None else float(seconds)
    if resolved <= 0:
        raise ValueError("projection_wait_seconds must be positive")
    return resolved


class KnowledgeService:
    """The application service behind the CLI, local API and MCP surfaces."""

    def __init__(
        self,
        store: EventStore,
        projector: GraphProjector,
        *,
        audit_log: AuditLog | None = None,
        validator: ReadModelValidator | None = None,
        max_token_budget: int = DEFAULT_MAX_TOKEN_BUDGET,
        default_actor: str = "operator",
        publish_capacity_bytes: int | None = None,
        repair_cooldown_seconds: float = 1.0,
        projection_wait_seconds: float | None = None,
        manual_gates: bool | None = None,
    ) -> None:
        self._store = store
        self._projector = projector
        self._audit = audit_log if audit_log is not None else AuditLog(store)
        self._validator = validator if validator is not None else ReadModelValidator()
        self._max_token_budget = max_token_budget
        self._default_actor = default_actor
        # SUB-219: the manual-gates default is resolved on first write, not at
        # construction — reading the env here would import autoreview into
        # every query process. The explicit override is preserved.
        self._manual_gates_override = manual_gates
        self._publish_capacity_bytes, self._artifact_cap_bytes = _resolve_publish_capacity(
            store, publish_capacity_bytes
        )
        self._repair_cooldown_seconds = float(repair_cooldown_seconds)
        self._projection_wait_override = (
            None if projection_wait_seconds is None else _resolve_projection_wait(projection_wait_seconds)
        )
        self._repair_lock = threading.Lock()
        self._repair_unavailable_until = 0.0
        self._snapshot_cache: dict[tuple[str, str], _Snapshot] = {}
        self._cache_lock = threading.Lock()
        #: Diagnostics: full canonical payload builds spent fitting the last
        #: query response to its token budget. 1 means the trim search was
        #: skipped (the untrimmed payload fit); ≈log2(results)+5 means it ran.
        #: Tests assert on this counter instead of a wall clock.
        self.trim_builds = 0
        # Lifecycle engines (Tasks 5/6) share one evidence-scope hook so the
        # relearn quarantine excludes the same evidence from scoring and from
        # review counts (Task 6 concern #2). The production engine is wired to
        # the projector's generation root so its verified backup covers the
        # whole protected set (SQLite + CURRENT pointer + generations/), not
        # just the database file (relearn contract "Backup and rollback").
        # The engines are write/ops-only: SUB-219 defers their construction to
        # first use (``_score_engine``/``_review_engine``/``_scheduler``/
        # ``_relearn_engine`` properties below import the module lazily), so a
        # read-only ``query`` process pays ≈40 MB less import floor.
        self._evidence_scope = self._relearn_scope

    def _current_manual_gates(self) -> bool:
        """The effective manual-gates flag: the explicit override, else the env default.

        Resolving the default at call time (rather than caching it in
        ``__init__``) is the documented seam for a module-level default: it
        keeps ``monkeypatch.setattr(service, ...)`` and env-var patches
        working, and — because the query path never writes — it keeps
        :mod:`know_your_context.autoreview` off the read floor (SUB-219).
        """
        return _resolve_manual_gates(self._manual_gates_override)

    @property
    def _relearn_engine(self) -> RelearnEngine:
        engine = self.__dict__.get("_relearn_engine")
        if engine is None:
            engine = _lazy_attr("RelearnEngine")(
                self._store,
                generation_dir=self._projector._output_root,  # noqa: SLF001 - same-package wiring (mcp_server precedent)
            )
            self.__dict__["_relearn_engine"] = engine
        return engine

    @property
    def _score_engine(self) -> ScoreEngine:
        engine = self.__dict__.get("_score_engine")
        if engine is None:
            engine = _lazy_attr("ScoreEngine")(self._store, evidence_scope=self._evidence_scope)
            self.__dict__["_score_engine"] = engine
        return engine

    @property
    def _review_engine(self) -> ReviewEngine:
        engine = self.__dict__.get("_review_engine")
        if engine is None:
            engine = _lazy_attr("ReviewEngine")(
                self._store,
                registry=self._relearn_engine.registry,
                evidence_scope=self._evidence_scope,
            )
            self.__dict__["_review_engine"] = engine
        return engine

    @property
    def _scheduler(self) -> DueReviewScheduler:
        scheduler = self.__dict__.get("_scheduler")
        if scheduler is None:
            scheduler = _lazy_attr("DueReviewScheduler")(self._store, self._review_engine)
            self.__dict__["_scheduler"] = scheduler
        return scheduler

    # ------------------------------------------------------------- introspection

    def _relearn_scope(self) -> tuple[frozenset[str], frozenset[str]]:
        """The shared ``(compatible, quarantined)`` evidence scope.

        Both scoring (Task 5) and review (Task 6) consume this hook, so a
        relearn quarantine excludes the same evidence everywhere instead of
        only in the review count (Task 6 concern #2).

        The source-version filter is only meaningful once a source manifest
        exists. A store that never recorded a source version has nothing to be
        incompatible with, so the compatible set is "every recorded evidence
        source version" rather than the empty fail-closed set — otherwise a
        freshly built store could never score anything. Once the registry holds
        rows, ``active() is None`` (all CURRENT pending an operator decision)
        fails closed exactly as the relearn contract requires.
        """
        quarantined = self._relearn_engine.quarantined_evidence_ids()
        compatible = self._relearn_engine.compatible_source_version_ids()
        if not compatible:
            with self._store.read() as conn:
                registry_rows = conn.execute("SELECT COUNT(*) AS n FROM source_version").fetchone()
            if registry_rows is not None and int(registry_rows["n"]) == 0:
                compatible = self._evidence_source_versions()
        return compatible, quarantined

    def _evidence_source_versions(self) -> frozenset[str]:
        with self._store.read() as conn:
            rows = conn.execute("SELECT DISTINCT source_version_id FROM evidence").fetchall()
        return frozenset(str(row["source_version_id"]) for row in rows if row["source_version_id"] is not None)

    def snapshot_cache_keys(self) -> list[tuple[str, str]]:
        """The warm cache keys: ``(graph_content_hash, projection_version)`` only."""
        with self._cache_lock:
            return sorted(self._snapshot_cache)

    # ------------------------------------------------------------------ plumbing

    @staticmethod
    def _request_hash(payload: Any) -> str:
        return hashlib.sha256(canonical_json(json.loads(canonical_json(payload))).encode("utf-8")).hexdigest()

    def _begin(
        self, operation: str, request_payload: Any, actor: str | None, idempotency_key: str | None
    ) -> Invocation:
        invocation = Invocation.create(
            operation,
            request_hash=self._request_hash(request_payload),
            actor=actor or self._default_actor,
            idempotency_key=idempotency_key,
        )
        self._audit.begin(invocation)
        return invocation

    def _finish_success(self, invocation: Invocation, started: float, result_references: dict[str, Any]) -> None:
        # Spec 7.7 read path: the same shared outcome shape as the mutation
        # paths (audit.success_outcome, c5792f9). A read never moves the
        # projection, so its projection outcome is "unchanged" — distinct from
        # a mutation's "appended" and a failure's "skipped".
        self._audit.complete(
            invocation.invocation_id,
            success_outcome(
                invocation,
                started,
                result_references=result_references,
                projection_outcome="unchanged",
            ),
        )

    def _finish_failure(self, invocation: Invocation, started: float, error: BaseException) -> None:
        code = error.code if isinstance(error, KnowledgeError) else f"{type(error).__name__}: {error}"
        references = getattr(error, "audit_references", None)
        self._audit.complete(
            invocation.invocation_id,
            InvocationOutcome(
                status="failure",
                result_references=dict(references) if isinstance(references, Mapping) else {},
                error=code,
                projection_outcome="skipped",
                duration_ms=int((time.monotonic() - started) * 1000),
                correlation_id=invocation.invocation_id,
            ),
        )

    # ------------------------------------------------------------------ snapshot

    def _try_snapshot(self, required_watermark: int) -> _Snapshot | None:
        """A validated active snapshot covering *required_watermark*, or None."""
        manifest = self._projector.active_manifest()
        generation = self._projector.active_generation_dir()
        if manifest is None or generation is None:
            return None
        manifest_watermark = int(manifest.get("source_knowledge_high_watermark", -1))
        store_watermark = self._store.knowledge_high_watermark()
        if manifest_watermark > store_watermark:
            # F-2: the manifest claims coverage ahead of the store — impossible
            # for an honest build (a rebuild with a future upto_knowledge_seq
            # wrote it, or a restore regressed the store). Treat it as stale so
            # the read path repairs to an honest watermark instead of freezing
            # the read model permanently.
            return None
        if manifest_watermark < required_watermark:
            return None
        if manifest.get("projection_version") != self._store.projection_version():
            return None
        key = (str(manifest["graph_content_hash"]), str(manifest["projection_version"]))
        with self._cache_lock:
            cached = self._snapshot_cache.get(key)
        if cached is not None:
            return cached
        graph_bytes = (generation / "graph.json").read_bytes()
        if hashlib.sha256(graph_bytes).hexdigest() != manifest["graph_content_hash"]:
            return None
        if not self._validator.validate(generation, manifest).ok:
            return None
        graph = json.loads(graph_bytes.decode("utf-8"))
        nodes = {str(node["id"]): dict(node) for node in graph.get("nodes", []) if isinstance(node, dict)}
        snapshot = _Snapshot(manifest, nodes, BudgetedTraversal.from_graph_json(graph))
        with self._cache_lock:
            if len(self._snapshot_cache) >= _MAX_SNAPSHOT_CACHE:
                del self._snapshot_cache[sorted(self._snapshot_cache)[0]]
            self._snapshot_cache[key] = snapshot
        return snapshot

    def _repair_projection_once(self) -> bool:
        """One repair pass; ``True`` when another process holds the build lock.

        F-2: a manifest whose watermark is *ahead* of the store (poisoned
        ``upto_knowledge_seq``, or a restore that regressed the store) also
        poisons the activation CAS marker, and the honest rebuild may
        legitimately shrink — the store cannot grow backwards. Both are
        handled here: heal the marker, then rebuild with shrink scoped to
        exactly this condition. The ordinary path stays ``repair_if_stale``.

        B2 (SUB-173): ``ProjectorBusy`` is *not* a repair failure — it means a
        peer process is publishing right now. It is reported to the caller so
        the read can wait for that publication instead of calling the
        projection stale.
        """
        manifest = self._projector.active_manifest()
        ahead = (
            manifest is not None
            and int(manifest.get("source_knowledge_high_watermark", -1)) > self._store.knowledge_high_watermark()
        )
        try:
            if ahead:
                self._store.heal_lying_projection_watermark()
                self._projector.rebuild(allow_shrink=True)
            else:
                self._projector.repair_if_stale()
        except ProjectorBusy:
            return True  # a peer is building; the caller waits for it
        return False

    def _await_concurrent_builder(self, required_watermark: int) -> _Snapshot | None:
        """Poll (bounded) for the peer's publication after losing the lock.

        Only called when a repair attempt was refused because another process
        holds the rebuild lock. Returns the covering snapshot the moment the
        peer activates it, or ``None`` once the wait budget is exhausted (the
        peer crashed, or is building a generation that still does not cover).

        SUB-198: the historical wait was a fixed wall-clock budget that failed
        the read even while the peer was demonstrably still building — a
        50-process L4 storm measured 49/50 ``STALE_PROJECTION`` because the
        winner's rebuild, slowed by the same store-open/audit contention every
        reader pays, outlasted the 5 s budget. The rebuild lock is ``flock(2)``
        (auto-released on process death), so a *held* lock is a liveness
        signal, not a guess: after the courtesy budget, the reader keeps
        polling only while the peer provably holds the lock, with an
        exponentially backing-off, jittered poll so dozens of waiting readers
        do not add store contention to the build they are waiting on. The
        fixed budget is retained as the courtesy minimum (bounded-wait tests
        and the wedged-peer case rely on it); the hard cap bounds only a peer
        so wedged it never releases. Called while holding ``_repair_lock``.
        """
        wait = _current_projection_wait(self._projection_wait_override)
        budget_deadline = time.monotonic() + wait
        hard_cap = time.monotonic() + _PROJECTION_WAIT_HARD_CAP_SECONDS
        backoff = _PROJECTION_WAIT_POLL_SECONDS
        while True:
            # Jitter the poll: dozens of readers waking on the same tick
            # hammer the reader-writer lock even when they are only checking
            # a pointer; the backoff below keeps them from hammering the
            # store the builder is reading.
            time.sleep(backoff * (1.0 + random.random()))
            snapshot = self._try_snapshot(required_watermark)
            if snapshot is not None:
                return snapshot
            now = time.monotonic()
            if now >= hard_cap:
                return None
            if now >= budget_deadline and not self._peer_still_building():
                # Budget spent and the lock is free: the peer either published
                # (covered above), crashed (flock auto-released), or gave up.
                # Stop so the read fails typed and retryable instead of
                # spinning against a dead builder.
                return None
            backoff = min(backoff * _PROJECTION_WAIT_BACKOFF_FACTOR, _PROJECTION_WAIT_MAX_BACKOFF_SECONDS)

    def _peer_still_building(self) -> bool:
        """True while another process holds the projector's rebuild flock.

        A non-destructive probe: tries ``flock(LOCK_EX | LOCK_NB)`` on the
        rebuild lock file and immediately releases if it succeeds. ``flock``
        blocks a second descriptor (even in the same process) while a peer
        holds the lock, and is auto-released on process death, so a lock that
        cannot be acquired is *proof* a live peer is mid-rebuild — not a stale
        artifact. A missing lock file means nobody has started a build.
        """
        lock_path = self._projector._output_root / "projector.lock"  # noqa: SLF001 - same-package wiring (mcp_server precedent)
        if fcntl is None:
            return False
        try:
            fd = os.open(lock_path, os.O_RDONLY)
        except OSError:
            return False
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return True  # held by a live peer
            fcntl.flock(fd, fcntl.LOCK_UN)
            return False
        finally:
            os.close(fd)

    def _snapshot(self, required_watermark: int) -> _Snapshot:
        snapshot = self._try_snapshot(required_watermark)
        if snapshot is not None:
            return snapshot
        # A stale read triggers one synchronous repair and one retry (7.6). The
        # cooldown (F-7) engages only after a repair attempt that still did not
        # cover the requirement — the watermark moved during the rebuild, which
        # under a sustained write stream would otherwise make every reader pay
        # a full rebuild and still fail. Within the window a stale read fails
        # typed and retryable instead; a repair that covers its read clears the
        # cooldown, so the normal write→repair flow is unaffected.
        busy_peer = False
        with self._repair_lock:
            # Re-check under the lock: a concurrent reader may just have repaired.
            snapshot = self._try_snapshot(required_watermark)
            if snapshot is None and time.monotonic() >= self._repair_unavailable_until:
                busy_peer = self._repair_projection_once()
                snapshot = self._try_snapshot(required_watermark)
                if snapshot is None and busy_peer:
                    # B2: another process is publishing — wait for it rather than
                    # reporting a projection that is being built as stale.
                    snapshot = self._await_concurrent_builder(required_watermark)
                if snapshot is None:
                    self._repair_unavailable_until = time.monotonic() + self._repair_cooldown_seconds
                else:
                    self._repair_unavailable_until = 0.0
        if snapshot is None:
            if busy_peer:
                raise StaleProjectionUnavailable(
                    f"the active projection does not cover knowledge watermark {required_watermark}: "
                    f"another process was rebuilding it but did not publish before releasing the "
                    f"rebuild lock (the reader rides out a held lock past the "
                    f"{_current_projection_wait(self._projection_wait_override):g}s courtesy "
                    f"budget and gave up only once the peer was gone)"
                )
            raise StaleProjectionUnavailable(
                f"the active projection does not cover knowledge watermark {required_watermark}"
            )
        return snapshot

    # ------------------------------------------------------------------ helpers

    @staticmethod
    def _scores_of(node: dict[str, Any]) -> dict[str, Any]:
        """The numeric score block; a node without one scores as zero.

        ``node["confidence"]`` in the read model is the Graphify edge label
        (``EXTRACTED``/``INFERRED``/``AMBIGUOUS``), never a number — the numeric
        confidence lives in ``node["scores"]["confidence"]`` (projection.py).
        """
        raw = node.get("scores")
        return raw if isinstance(raw, dict) else {}

    @classmethod
    def _result_node(cls, node: dict[str, Any]) -> ResultNode:
        scores = cls._scores_of(node)
        return ResultNode(
            node_id=str(node["id"]),
            summary=_redacted_content(str(node.get("label") or node["id"]), max_length=_MAX_SUMMARY_LENGTH),
            domain=str(node.get("domain", "")),
            kind=str(node.get("kind", "")),
            version=int(node.get("version", 1)),
            confidence=score_text(scores.get("confidence", "0")),
            p=score_text(scores.get("p", "0")),
        )

    @classmethod
    def _node_view(cls, node: dict[str, Any]) -> NodeView:
        scores = cls._scores_of(node)
        provenance = tuple(
            _redacted_content(str(item), max_length=_MAX_PROVENANCE_LENGTH)
            for item in node.get("provenance", [])
            if isinstance(item, str)
        )
        return NodeView(
            node_id=str(node["id"]),
            summary=_redacted_content(str(node.get("label") or node["id"]), max_length=_MAX_SUMMARY_LENGTH),
            domain=str(node.get("domain", "")),
            kind=str(node.get("kind", "")),
            version=int(node.get("version", 1)),
            lifecycle_status=str(node.get("lifecycle_status", "")),
            source_version_id=str(node.get("source_version_id", "")),
            provenance=provenance,
            context_tags=tuple(
                _redacted_content(str(tag), max_length=_MAX_SUMMARY_LENGTH)
                for tag in node.get("context_tags", [])
                if isinstance(tag, str)
            ),
            confidence=score_text(scores.get("confidence", "0")),
            p=score_text(scores.get("p", "0")),
        )

    def _evidence_ids_by_node(self, node_ids: list[str], upto_knowledge_seq: int) -> dict[str, tuple[str, ...]]:
        """Snapshot-consistent evidence IDs: nothing beyond the read watermark."""
        if not node_ids:
            return {}
        with self._store.read() as conn:
            rows = conn.execute(
                "SELECT e.node_id AS node_id, e.evidence_id AS evidence_id FROM evidence e "
                "JOIN event_log ev ON e.event_seq = ev.event_seq "
                "WHERE ev.knowledge_seq IS NOT NULL AND ev.knowledge_seq <= ? "
                "ORDER BY e.evidence_id",
                (upto_knowledge_seq,),
            ).fetchall()
        result: dict[str, list[str]] = {}
        for row in rows:
            node_id = str(row["node_id"])
            if node_id in set(node_ids):
                result.setdefault(node_id, []).append(str(row["evidence_id"]))
        return {node_id: tuple(ids) for node_id, ids in result.items()}

    def _recommendations(
        self,
        results: list[ResultNode],
        *,
        required_watermark: int,
        at: datetime,
    ) -> RecommendationBlock:
        """Deterministic three-list block; structured references, never raw text."""
        evidence_map = self._evidence_ids_by_node([result.node_id for result in results], required_watermark)
        expiry = at + timedelta(days=_RECOMMENDATION_EXPIRY_DAYS)
        best: list[RecommendationItem] = []
        recommended: list[RecommendationItem] = []
        unnecessary: list[RecommendationItem] = []
        for result in results:
            evidence_ids = evidence_map.get(result.node_id, ())
            p_score = Decimal(result.p)
            if len(evidence_ids) >= 2 and p_score >= Decimal("0.7"):
                learned_class, reasons, target, promoted = (
                    "validated_practice",
                    ("HIGH_P", "RECENT_EVIDENCE"),
                    best,
                    True,
                )
            elif len(evidence_ids) >= 2 and p_score < Decimal("0.3"):
                learned_class, reasons, target, promoted = "anti_pattern", ("LOW_P",), unnecessary, False
            elif len(evidence_ids) == 1:
                # One observation can never promote: candidates land in
                # `recommendations` with promoted=False (contract 1.0.0).
                learned_class, reasons, target, promoted = "candidate", ("INSUFFICIENT_EVIDENCE",), recommended, False
            else:
                reasons = ("MEDIUM_P",) if p_score >= Decimal("0.3") else ("UNSCORED",)
                learned_class, reasons, target, promoted = "operating_procedure", reasons, recommended, False
            item = RecommendationItem(
                action_id=f"act-{result.node_id}",
                label=f"{learned_class} node {result.node_id}",
                source_node_ids=(result.node_id,),
                source_node_versions=(result.version,),
                evidence_ids=evidence_ids,
                learned_class=learned_class,
                reason_codes=reasons,
                expiry=expiry,
                promoted=promoted,
            )
            target.append(item)
        return RecommendationBlock(
            best_actions=tuple(best[:_RECOMMENDATION_LIST_CAP]),
            recommendations=tuple(recommended[:_RECOMMENDATION_LIST_CAP]),
            unnecessary_actions=tuple(unnecessary[:_RECOMMENDATION_LIST_CAP]),
        )

    @staticmethod
    def _knowledge_payload_tokens(
        results: list[ResultNode],
        *,
        confidence: str,
        node_versions: dict[str, int],
        provenance: tuple[str, ...],
        recommendations: RecommendationBlock,
    ) -> int:
        if not results:
            return 0
        return estimated_tokens_of_payload(
            {
                "confidence": confidence,
                "node_versions": node_versions,
                "provenance": list(provenance),
                "recommendations": json.loads(canonical_json(recommendations.model_dump(mode="json"))),
                "results": [result.model_dump(mode="json") for result in results],
            }
        )

    @staticmethod
    def _finalize_query(base: dict[str, Any]) -> QueryResponse:
        """Fixed-point the self-referential ``estimated_tokens`` field."""
        estimate = 0
        response = QueryResponse(**base, estimated_tokens=estimate)
        for _ in range(12):
            response = QueryResponse(**base, estimated_tokens=estimate)
            new_estimate = estimated_tokens(response.canonical_payload())
            if new_estimate == estimate:
                return response
            estimate = new_estimate
        return response

    @staticmethod
    def _aggregate_confidence(results: list[ResultNode]) -> str:
        if not results:
            return "0.000000000000"
        total = sum((Decimal(result.confidence) for result in results), Decimal(0))
        return score_text(total / Decimal(len(results)))

    # ------------------------------------------- code-index fallback (SUB-177)

    def _code_index_results(self, request: QueryRequest) -> list[tuple[ResultNode, str]]:
        """Lexical symbol hits from the ingested code index, ranked deterministically.

        Only consulted after the router reports ``no_match``/``ambiguous``:
        the knowledge projection always wins its own matches. Exact name hits
        rank before case-insensitive exact hits, which rank before substring
        hits; every stage dedupes by node id, so the output order is a pure
        function of the store's contents. Each result carries a fixed
        mid-confidence (a lexical hit, not a learning-scored one) and a
        ``code://path#L<line>`` provenance string.
        """
        _files, symbols = self._store.code_index_size()
        if symbols == 0:
            return []
        tokens = _PURPOSE_TOKEN_RE.findall(request.purpose)[:_CODE_INDEX_FALLBACK_MAX_TOKENS]
        if not tokens:
            return []
        ranked = self._rank_code_index_symbols(tokens)
        out: list[tuple[ResultNode, str]] = []
        for row in ranked[:_CODE_INDEX_FALLBACK_MAX_RESULTS]:
            summary = _redacted_content(
                f"{row.name} — {row.kind} in {row.path}:{row.line}", max_length=_MAX_SUMMARY_LENGTH
            )
            node = ResultNode(
                node_id=row.node_id,
                summary=summary,
                domain=str(PrimaryDomain.P1.value),
                kind=str(row.kind),
                version=1,
                confidence=_CODE_INDEX_FALLBACK_CONFIDENCE,
                p="0.000000000000",
            )
            out.append((node, f"code://{row.path}#L{row.line}"))
        return out

    def _rank_code_index_symbols(self, tokens: list[str]) -> list[Any]:
        """Exact → case-insensitive → substring symbol ranking, deduped by node id.

        The substring stage is gated PER TOKEN (L1 run2 W2-2): a token with
        its own exact/CI hit costs no scan, but one exact hit must not silence
        the net for the query's other tokens — 'adversarial cache test error
        detection' used to answer with only the decoy ``cache`` import in
        ``agent_cost_benchmark.py`` because the global ``if not ranked`` skip
        never let ``adversarial``/``test``/``error`` reach
        ``test_adversarial_field_names``/``test_all_items_are_errors`` in
        ``adversarial_ccr_tests.py`` (w2_hit_rate 0.75 vs 1.0 both opponents).
        """
        seen: set[str] = set()
        ranked: list[Any] = []
        exact_hit_tokens: set[str] = set()

        def absorb(rows: list[Any]) -> int:
            added = 0
            for row in rows:
                if row.node_id not in seen:
                    seen.add(row.node_id)
                    ranked.append(row)
                    added += 1
            return added

        for token in tokens:
            if absorb(self._store.symbols_named(token)):
                exact_hit_tokens.add(token)
        for token in tokens:
            if absorb(self._store.symbols_named(token, case_insensitive=True)):
                exact_hit_tokens.add(token)
        # The substring stage is a table scan per token — a recall net only,
        # never a rank booster on the exact-hit path (measured: 46/50 storm
        # queries timed out at 120 s when it ran unconditionally, L3/SUB-177).
        # Only tokens with no exact/CI hit of their own pay for the scan.
        for token in tokens:
            if len(ranked) >= _CODE_INDEX_FALLBACK_MAX_RESULTS:
                break
            if token in exact_hit_tokens:
                continue
            absorb(self._store.symbols_containing(token, limit=_CODE_INDEX_FALLBACK_MAX_RESULTS))
        return ranked

    def _finalize_code_index_query(
        self,
        meta: dict[str, Any],
        pairs: list[tuple[ResultNode, str]],
        request: QueryRequest,
    ) -> QueryResponse:
        """Budget-fit the fallback response exactly like the ranked path does."""
        truncated = False
        while True:
            results = [node for node, _prov in pairs]
            confidence = self._aggregate_confidence(results)
            node_versions = {node.node_id: node.version for node in results}
            provenance = tuple(sorted({prov for _node, prov in pairs}))[:_MAX_PROVENANCE_ENTRIES]
            response = self._finalize_query(
                {
                    **meta,
                    "truncated": truncated,
                    "routing": "code_index_fallback",
                    "candidates": (),
                    "confidence": confidence,
                    "node_versions": node_versions,
                    "provenance": provenance,
                    "results": tuple(results),
                    "recommendations": RecommendationBlock.empty(),
                    "access_only": False,
                    "knowledge_payload_tokens": self._knowledge_payload_tokens(
                        results,
                        confidence=confidence,
                        node_versions=node_versions,
                        provenance=provenance,
                        recommendations=RecommendationBlock.empty(),
                    ),
                }
            )
            if response.estimated_tokens <= request.token_budget:
                return response
            if not results:
                raise MetadataExceedsBudget(
                    f"mandatory metadata alone needs {response.estimated_tokens} tokens "
                    f"over the {request.token_budget}-token budget"
                )
            pairs = pairs[:-1]
            truncated = True

    # --------------------------------------------------------------------- query

    @staticmethod
    def _import_evidence(request: QueryRequest) -> tuple[frozenset[str], frozenset[str]]:
        """The names and module paths the query's import block binds.

        Read from ``request.purpose`` — the only query-side field the store
        holds — so every component of the ordering names a source:

        * names   → compared against a candidate's ``symbols.name`` (the node
          label the projection carries);
        * modules → compared against a candidate's ``paths.path`` via its
          ``code://<path>#L<line>`` provenance.

        Both are the Python import grammar, not a heuristic guess: a
        ``from a.b import C, D`` line binds ``C``/``D`` from ``a/b.py``, and a
        plain ``import a.b`` binds the module ``a/b.py`` (and the name ``b``,
        exactly as the interpreter does).
        """
        names: set[str] = set()
        modules: set[str] = set()
        for line in request.purpose.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            relative = re.match(r"^from\s+(\.*)([\w.]*)\s+import\s+(.+)$", line)
            if relative:
                module = relative.group(2).replace(".", "/")
                if module:
                    modules.add(module + ".py")
                for piece in re.split(r"[,\s()]+", relative.group(3)):
                    piece = piece.strip().strip("()")
                    if not piece or piece == "*" or piece.startswith("#"):
                        continue
                    bound = piece.split(" as ")[0].strip()
                    if bound:
                        names.add(bound)
                continue
            plain = re.match(r"^import\s+([\w.]+)", line)
            if plain:
                target = plain.group(1)
                modules.add(target.replace(".", "/") + ".py")
                names.add(target.split(".")[-1])
        return frozenset(names), frozenset(modules)

    @staticmethod
    def _candidate_sort_key(
        node: dict[str, Any],
        names: frozenset[str],
        modules: frozenset[str],
    ) -> tuple[int, int, int, int, str]:
        """Evidence order for candidates the lexical index did not rank.

        Every component reads a column the store already holds:

        1. ``-named`` — is the node's ``symbols.name`` (projection ``label``)
           an imported name?  A query that imports ``BaseProcessor`` is asking
           for that definition, not for an arbitrary sibling.
        2. ``-module`` — does the node's ``paths.path`` (its ``code://``
           provenance) equal an imported module path?
        3. ``-defined`` — kinds that are definitions (``class``/``function``/
           ``method``) before ``constant``/``variable``; the extractor's
           ``import:`` bookkeeping last, because it is not a definition.
        4. ``line`` — earlier definition first (``symbols.line`` via the
           ``#L`` provenance suffix).
        5. ``node_id`` — the stable tie-break. It is last, and only ever
           distinguishes nodes that agree on all four evidence keys.

        Before this change every unranked node tied on a constant and fell
        straight to ``node_id``, whose body is a SHA-256 digest — an order
        with no relation to the query. On the RepoBench pool sample 86.7 % of
        candidate nodes are unranked, so that arbitrary order *was* the
        ranking for most of the answer.
        """
        label = str(node.get("label") or "")
        path, line = KnowledgeService._code_location(node)
        tags = node.get("context_tags") or ()
        kind = ""
        if isinstance(tags, (list, tuple)):
            for tag in tags:
                if isinstance(tag, str) and tag in _DEFINITION_KINDS:
                    kind = tag
                    break
        return (
            0 if label in names else 1,
            0 if path and path in modules else 1,
            _KIND_PRIORITY.get(kind, 3),
            line,
            str(node.get("id") or ""),
        )

    @staticmethod
    def _code_location(node: Mapping[str, Any]) -> tuple[str, int]:
        """The ``code://<path>#L<line>`` a node's provenance names, ``("", 0)`` if none.

        One parser for every reader of the path: the unranked evidence order
        (:meth:`_candidate_sort_key`) and the per-file aggregation both read
        the same column the projection already carries, so neither can drift
        from the other.
        """
        for item in node.get("provenance") or ():
            if isinstance(item, str) and item.startswith("code://"):
                head, _, tail = item[len("code://") :].partition("#L")
                return head, (int(tail) if tail.isdigit() else 0)
        return "", 0

    @staticmethod
    def _aggregate_candidates(
        ranked_hits: Sequence[RankedHit],
        candidate_ids: set[str],
        nodes: Mapping[str, dict[str, Any]],
        unranked: list[str],
    ) -> list[str]:
        """Order admitted candidates by the summed lexical evidence of their FILE.

        The shipped collapse emitted files in first-occurrence node order, so a
        file supported by nine hits ranked no better than its single best node
        and a file supported by one shot could lead. Here every admitted ranked
        node contributes its idf score to its ``code://`` path, the paths are
        ordered by that sum, and **one node per file** is emitted — the file's
        own highest-scoring node, earliest rank first on a tie.

        Measured on the five-instance subset
        (``docs/institutional/candidate-generation-cycle2.md`` §4): recall@10
        0.000 → 0.400, MRR@10 0.000 → 0.300, response tokens −34 %. The
        candidate set is untouched — same window, same seed budget, same
        ``primary_root_of`` skip — so this reorders evidence the answer already
        held; it never admits new nodes.

        Determinism: scores are ``Decimal`` summed in rank order, the sort key
        is ``(-sum, first rank, path)`` — a total order with no reliance on
        dict insertion order, so the same snapshot yields the same list on
        every run. A ranked node with no ``code://`` path is its own group and
        keeps its score position; the unranked tail keeps the evidence order it
        already had.
        """
        zero = Decimal(0)
        totals: dict[str, Decimal] = {}
        best: dict[str, tuple[tuple[int, Decimal, int], str]] = {}
        for position, hit in enumerate(ranked_hits):
            node_id = str(hit.node_id)
            if node_id not in candidate_ids:
                continue
            node = nodes.get(node_id, {})
            path, _line = KnowledgeService._code_location(node)
            # A node with no source path cannot be aggregated with siblings;
            # its own id keys a singleton group so it keeps its score rank.
            key = path or f"\x00{node_id}"
            score = Decimal(hit.score)
            totals[key] = totals.get(key, zero) + score
            # The file's representative is its best *symbol* node: a module or
            # branch node carries the file's own label and can outscore the
            # class inside it, but the answer's unit is a symbol, so a scored
            # leaf wins the slot whenever the file has one. Ties: earlier rank.
            preference = (0 if node.get("kind") == "branch" else 1, score, -position)
            prior = best.get(key)
            if prior is None or preference > prior[0]:
                best[key] = (preference, node_id)
        ordered_keys = sorted(totals, key=lambda key: (-totals[key], -best[key][0][2], key))
        emitted = [best[key][1] for key in ordered_keys]
        emitted_set = set(emitted)
        # One node per file applies to the WHOLE emission, not just the scored
        # head: the unranked tail keeps the evidence order it already had, minus
        # any node whose file is already represented. A node without a
        # ``code://`` path is its own singleton group and is never dropped here.
        represented = set(ordered_keys)
        tail = [
            node_id
            for node_id in unranked
            if node_id not in emitted_set
            and (KnowledgeService._code_location(nodes.get(node_id, {}))[0] or f"\x00{node_id}")
            not in represented
        ]
        return emitted + tail

    @staticmethod
    def _ordered_candidates(
        snapshot: _Snapshot,
        root_node_id: str,
        candidate_ids: set[str],
        request: QueryRequest,
    ) -> list[str]:
        """Relevance-ordered candidate ids: the traversal window plus the routed root's lexical hits.

        Relevance order comes from the index itself, so the field-rank
        tie-break survives. Candidates the index did not rank are ordered by
        the import evidence the store holds (see :meth:`_candidate_sort_key`),
        never by the digest inside ``node_id``.

        B1 (SUB-175): spec 8 bounds traversal by *relevance*, so a positive
        lexical hit attributed to the routed root must never be windowed out
        by the traversal budget (measured: a 328-node applied corpus let the
        default ``max_nodes=64`` BFS window exclude the exact ``Cls17`` match
        and the query returned only generic branch nodes). Seeding is bounded
        by ``max_nodes``; small graphs are unaffected because their hits
        already sit inside the window.

        The admitted ranked nodes are then collapsed per file and ordered by
        their summed score (:meth:`_aggregate_candidates`), which is the only
        change this function makes to ranking — the candidate set is exactly
        the one the window and the seed budget produced.
        """
        terms = query_terms(request.purpose)
        for tag in request.context_tags:
            terms.extend(query_terms(tag))
        ranked_hits = snapshot.index.rank(terms)
        rank_order = {hit.node_id: position for position, hit in enumerate(ranked_hits)}
        seeded = 0
        for node_id in rank_order:
            if seeded >= request.max_nodes:
                break
            if node_id in candidate_ids or node_id not in snapshot.nodes:
                continue
            if snapshot.router.primary_root_of(node_id) != root_node_id:
                continue
            candidate_ids.add(node_id)
            seeded += 1
        names, modules = KnowledgeService._import_evidence(request)
        unranked = [node_id for node_id in candidate_ids if node_id not in rank_order]
        unranked.sort(
            key=lambda node_id: KnowledgeService._candidate_sort_key(
                snapshot.nodes.get(node_id, {}), names, modules
            )
        )
        ordered = KnowledgeService._aggregate_candidates(
            ranked_hits, candidate_ids, snapshot.nodes, unranked
        )
        # Name anchor (lever H, docs/institutional/lever-h-results.md): when the
        # query names a symbol that identifies exactly one file, that file's
        # node leads. Ordering only -- candidate set and index are untouched.
        eligible = {
            label
            for label in name_anchor.query_identifiers(request.purpose)
            if name_anchor.is_specific(label) and snapshot.label_file_counts.get(label) == 1
        }
        if eligible:
            ordered = name_anchor.promote(ordered, snapshot.nodes, eligible)
        return ordered

    def query(self, request: QueryRequest, *, actor: str | None = None) -> QueryResponse:
        started = time.monotonic()
        invocation = self._begin("knowledge.query", request.model_dump(mode="json"), actor, None)
        try:
            response = self._query(request, invocation)
        except KnowledgeError as error:
            error.audit_event_id = invocation.audit_event_id
            self._finish_failure(invocation, started, error)
            raise
        except Exception as error:
            self._finish_failure(invocation, started, error)
            raise
        self._finish_success(
            invocation,
            started,
            {
                "routing": response.routing,
                "results": len(response.results),
                "truncated": response.truncated,
                "estimated_tokens": response.estimated_tokens,
            },
        )
        return response

    def _query(self, request: QueryRequest, invocation: Invocation) -> QueryResponse:
        if request.token_budget < MINIMUM_TOKEN_BUDGET:
            raise BudgetTooSmall(
                f"token_budget {request.token_budget} is below the {MINIMUM_TOKEN_BUDGET}-token minimum"
            )
        if request.token_budget > self._max_token_budget:
            raise BudgetExceedsMax(f"token_budget {request.token_budget} exceeds the configured maximum")
        # The read linearization point (spec 7.5).
        required_watermark = self._store.knowledge_high_watermark()
        snapshot = self._snapshot(required_watermark)

        meta = {
            "audit_event_id": invocation.audit_event_id,
            "projection_version": snapshot.projection_version,
            "required_knowledge_watermark": required_watermark,
            "source_knowledge_high_watermark": snapshot.watermark,
            "stale": False,
        }

        if request.access_only:
            # Ambiguous surface: zero knowledge payload within the 160 cap.
            response = self._finalize_query(
                {
                    **meta,
                    "truncated": False,
                    "routing": "access_only",
                    "candidates": (),
                    "confidence": "0.000000000000",
                    "node_versions": {},
                    "provenance": (),
                    "results": (),
                    "recommendations": RecommendationBlock.empty(),
                    "access_only": True,
                    "knowledge_payload_tokens": 0,
                }
            )
            cap = min(request.token_budget, ACCESS_ONLY_TOKEN_CAP)
            if response.estimated_tokens > cap:
                raise MetadataExceedsBudget("the access-only zero-payload response exceeds its cap")
            return response

        outcome = snapshot.router.route(
            domain=request.domain,
            purpose=request.purpose,
            context_tags=request.context_tags,
        )
        if outcome.status == "missing_root":
            raise PrimaryRootMissing(
                f"primary root {outcome.domain.value if outcome.domain else request.domain!r} is absent from the "
                "active projection; there is no keyword fallback"
            )
        if outcome.status in {"ambiguous", "no_match"}:
            fallback_results = self._code_index_results(request)
            if fallback_results:
                return self._finalize_code_index_query(meta, fallback_results, request)
            return self._finalize_query(
                {
                    **meta,
                    "truncated": False,
                    "routing": outcome.status,
                    "candidates": tuple(outcome.candidates),
                    "confidence": "0.000000000000",
                    "node_versions": {},
                    "provenance": (),
                    "results": (),
                    "recommendations": RecommendationBlock.empty(),
                    "access_only": False,
                    "knowledge_payload_tokens": 0,
                }
            )

        assert outcome.root_node_id is not None  # guaranteed by direct/ranked
        allowlist = (
            frozenset(relation.value for relation in request.relation_allowlist)
            if request.relation_allowlist is not None
            else None
        )
        report = snapshot.traversal.traverse(
            outcome.root_node_id,
            depth=request.depth,
            mode=request.mode.value,
            relation_allowlist=allowlist,
            max_nodes=request.max_nodes,
            max_edges=request.max_edges,
        )

        consulted_ids = {node_id for node_id in report.nodes if node_id in snapshot.nodes}
        ordered_ids = self._ordered_candidates(snapshot, outcome.root_node_id, consulted_ids, request)
        consulted = [snapshot.nodes[node_id] for node_id in ordered_ids]
        node_versions = {str(node["id"]): int(node.get("version", 1)) for node in consulted}
        provenance = tuple(
            sorted(
                {
                    _redacted_content(str(item), max_length=_MAX_PROVENANCE_LENGTH)
                    for node in consulted
                    for item in node.get("provenance", [])
                    if isinstance(item, str)
                }
            )
        )[:_MAX_PROVENANCE_ENTRIES]

        ranked_results = [self._result_node(snapshot.nodes[node_id]) for node_id in ordered_ids]

        return self._fit_results_to_budget(
            ranked_results,
            base={**meta, "routing": outcome.status},
            node_versions=node_versions,
            provenance=provenance,
            required_watermark=required_watermark,
            at=invocation.started_at,
            token_budget=request.token_budget,
        )

    def _build_query_response(
        self,
        ranked: Sequence[ResultNode],
        count: int,
        *,
        base: dict[str, Any],
        node_versions: dict[str, int],
        provenance: tuple[str, ...],
        required_watermark: int,
        at: datetime,
        truncated: bool,
    ) -> QueryResponse:
        """The response for the first ``count`` results, budget-fitted once."""
        results = list(ranked[:count])
        block = self._recommendations(results, required_watermark=required_watermark, at=at)
        confidence = self._aggregate_confidence(results)
        return self._finalize_query(
            {
                **base,
                "truncated": truncated,
                "candidates": (),
                "confidence": confidence,
                "node_versions": node_versions,
                "provenance": provenance,
                "results": tuple(results),
                "recommendations": block,
                "access_only": False,
                "knowledge_payload_tokens": self._knowledge_payload_tokens(
                    results,
                    confidence=confidence,
                    node_versions=node_versions,
                    provenance=provenance,
                    recommendations=block,
                ),
            }
        )

    def _fit_results_to_budget(
        self,
        ranked: Sequence[ResultNode],
        *,
        base: dict[str, Any],
        node_versions: dict[str, int],
        provenance: tuple[str, ...],
        required_watermark: int,
        at: datetime,
        token_budget: int,
    ) -> QueryResponse:
        """The longest prefix of ``ranked`` whose response fits ``token_budget``.

        The shipped loop dropped one result per iteration and re-serialised the
        whole canonical payload each time — 330 → 90 results is ~240 full
        re-serialisations (measured 2,478 ms against 82 ms untrimmed on
        ``sphinx-doc/sphinx``, ``docs/institutional/candidate-generation-cycle2.md``
        §4.5). Two changes remove that cost without changing the answer:

        1. **No trimming when nothing needs trimming.** The untrimmed payload is
           built once; if it fits, that build *is* the answer and the search
           never runs.
        2. **Logarithmic search, not linear.** ``estimated_tokens`` grows with
           the result prefix, so the largest fitting prefix is found by binary
           search (≈log2 n builds) instead of n.

        A bounded upward verification follows the search, because the trim flag
        and the recommendation block make the size function only *practically*
        monotone (a truncated response can be one byte longer than the untruncated
        one). It costs at most ``_TRIM_VERIFY_STEPS`` builds and never returns a
        response that does not fit.

        ``self.trim_builds`` records how many full payload builds the call
        spent — the deterministic work counter the tests assert against, in
        place of a wall clock.
        """
        total = len(ranked)
        builds = 0

        def build(count: int) -> QueryResponse:
            nonlocal builds
            builds += 1
            return self._build_query_response(
                ranked,
                count,
                base=base,
                node_versions=node_versions,
                provenance=provenance,
                required_watermark=required_watermark,
                at=at,
                truncated=count < total,
            )

        untrimmed = build(total)
        if untrimmed.estimated_tokens <= token_budget:
            self.trim_builds = builds
            return untrimmed
        if total == 0:
            self.trim_builds = builds
            raise MetadataExceedsBudget(
                f"mandatory metadata alone needs {untrimmed.estimated_tokens} tokens "
                f"over the {token_budget}-token budget"
            )

        low, high = 0, total - 1
        fitting: QueryResponse | None = None
        empty: QueryResponse | None = None
        while low <= high:
            mid = (low + high) // 2
            candidate = build(mid)
            if candidate.estimated_tokens <= token_budget:
                fitting = candidate
                low = mid + 1
            else:
                if mid == 0:
                    empty = candidate
                high = mid - 1
        if fitting is None:
            self.trim_builds = builds
            assert empty is not None  # binary search must have evaluated count 0
            raise MetadataExceedsBudget(
                f"mandatory metadata alone needs {empty.estimated_tokens} tokens "
                f"over the {token_budget}-token budget"
            )
        # Guard the non-monotone edge: a longer prefix that still fits wins.
        count = len(fitting.results)
        for _ in range(_TRIM_VERIFY_STEPS):
            if count >= total:
                break
            candidate = build(count + 1)
            if candidate.estimated_tokens > token_budget:
                break
            fitting = candidate
            count += 1
        self.trim_builds = builds
        return fitting

    # ------------------------------------------------------------------ get_node

    def get_node(self, node_id: str, *, actor: str | None = None) -> NodeResponse:
        started = time.monotonic()
        invocation = self._begin("knowledge.get_node", {"node_id": node_id}, actor, None)
        try:
            required_watermark = self._store.knowledge_high_watermark()
            snapshot = self._snapshot(required_watermark)
            node = snapshot.nodes.get(node_id)
            if node is None:
                raise NodeNotFound(f"node {node_id!r} is absent from the active projection")
            view = self._node_view(node)
            estimate = 0
            response = NodeResponse(
                audit_event_id=invocation.audit_event_id,
                projection_version=snapshot.projection_version,
                required_knowledge_watermark=required_watermark,
                source_knowledge_high_watermark=snapshot.watermark,
                stale=False,
                node=view,
            )
            for _ in range(12):
                candidate = response.model_copy(update={"estimated_tokens": estimate})
                new_estimate = estimated_tokens(candidate.canonical_payload())
                response = candidate
                if new_estimate == estimate:
                    break
                estimate = new_estimate
        except KnowledgeError as error:
            error.audit_event_id = invocation.audit_event_id
            self._finish_failure(invocation, started, error)
            raise
        except Exception as error:
            self._finish_failure(invocation, started, error)
            raise
        self._finish_success(invocation, started, {"node_id": node_id})
        return response

    # --------------------------------------------------------------- get_subtree

    def get_subtree(
        self,
        node_id: str,
        *,
        depth: int = 2,
        mode: str = "bfs",
        relation_allowlist: frozenset[str] | None = None,
        max_nodes: int = 64,
        max_edges: int = 256,
        token_budget: int = 1024,
        actor: str | None = None,
    ) -> SubtreeResponse:
        started = time.monotonic()
        invocation = self._begin(
            "knowledge.get_subtree",
            {
                "node_id": node_id,
                "depth": depth,
                "mode": mode,
                "relation_allowlist": sorted(relation_allowlist) if relation_allowlist else None,
                "max_nodes": max_nodes,
                "max_edges": max_edges,
                "token_budget": token_budget,
            },
            actor,
            None,
        )
        try:
            if token_budget < MINIMUM_TOKEN_BUDGET:
                raise BudgetTooSmall(f"token_budget {token_budget} is below the {MINIMUM_TOKEN_BUDGET}-token minimum")
            required_watermark = self._store.knowledge_high_watermark()
            snapshot = self._snapshot(required_watermark)
            if node_id not in snapshot.nodes:
                raise NodeNotFound(f"node {node_id!r} is absent from the active projection")
            report = snapshot.traversal.traverse(
                node_id,
                depth=depth,
                mode=mode,
                relation_allowlist=relation_allowlist,
                max_nodes=max_nodes,
                max_edges=max_edges,
            )
            nodes = [self._result_node(snapshot.nodes[nid]) for nid in report.nodes if nid in snapshot.nodes]
            edges = tuple(
                SubtreeEdge(source=link.source, target=link.target, relation=link.relation) for link in report.edges
            )
            cross = tuple(
                SubtreeEdge(source=link.source, target=link.target, relation=link.relation)
                for link in report.cross_edges
            )
            meta = {
                "audit_event_id": invocation.audit_event_id,
                "projection_version": snapshot.projection_version,
                "required_knowledge_watermark": required_watermark,
                "source_knowledge_high_watermark": snapshot.watermark,
                "stale": False,
            }
            truncated = False
            while True:
                response = SubtreeResponse(
                    **meta,
                    node_id=node_id,
                    nodes=tuple(nodes),
                    edges=edges,
                    cross_edges=cross,
                    guards_hit=report.guards_hit,
                    truncated=truncated,
                    knowledge_payload_tokens=estimated_tokens_of_payload(
                        {"nodes": [node.model_dump(mode="json") for node in nodes]}
                    )
                    if nodes
                    else 0,
                )
                estimate = 0
                for _ in range(12):
                    candidate = response.model_copy(update={"estimated_tokens": estimate})
                    new_estimate = estimated_tokens(candidate.canonical_payload())
                    response = candidate
                    if new_estimate == estimate:
                        break
                    estimate = new_estimate
                if response.estimated_tokens <= token_budget:
                    break
                if not nodes:
                    raise MetadataExceedsBudget("mandatory metadata exceeds the subtree budget")
                nodes = nodes[:-1]
                truncated = True
        except KnowledgeError as error:
            error.audit_event_id = invocation.audit_event_id
            self._finish_failure(invocation, started, error)
            raise
        except Exception as error:
            self._finish_failure(invocation, started, error)
            raise
        self._finish_success(
            invocation, started, {"node_id": node_id, "nodes": len(response.nodes), "truncated": response.truncated}
        )
        return response

    # ------------------------------------- retrieval verbs (contract v2, G1)
    #
    # Operator ruling 2026-10-26 (progress.md) and addendum
    # ``docs/contracts/retrieval-verbs-v2.md``: path/explain/affected/god_nodes
    # are read-only verbs over the published graph artifact. Each one is one
    # audited invocation (``knowledge.<verb>``), linearizes at invocation
    # start like every other read, and honors the frozen token-budget
    # semantics: list payloads truncate deterministically (``truncated=True``);
    # the path payload is atomic and fails typed when it cannot fit.

    def _read_meta(self, invocation: Invocation, snapshot: _Snapshot, required_watermark: int) -> dict[str, Any]:
        return {
            "audit_event_id": invocation.audit_event_id,
            "projection_version": snapshot.projection_version,
            "required_knowledge_watermark": required_watermark,
            "source_knowledge_high_watermark": snapshot.watermark,
            "stale": False,
        }

    def _check_verb_budget(self, token_budget: int) -> None:
        if token_budget < MINIMUM_TOKEN_BUDGET:
            raise BudgetTooSmall(f"token_budget {token_budget} is below the {MINIMUM_TOKEN_BUDGET}-token minimum")
        if token_budget > self._max_token_budget:
            raise BudgetExceedsMax(f"token_budget {token_budget} exceeds the configured maximum")

    @staticmethod
    def _finalize_estimate(response: Any) -> Any:
        """Fixed-point the self-referential ``estimated_tokens`` field."""
        estimate = 0
        for _ in range(12):
            candidate = response.model_copy(update={"estimated_tokens": estimate})
            new_estimate = estimated_tokens(candidate.canonical_payload())
            response = candidate
            if new_estimate == estimate:
                break
            estimate = new_estimate
        return response

    def path(self, from_id: str, to_id: str, *, token_budget: int = 1024, actor: str | None = None) -> PathResponse:
        """The deterministic shortest directed path; ``no_path`` is a typed result."""
        started = time.monotonic()
        invocation = self._begin(
            "knowledge.path", {"from_id": from_id, "to_id": to_id, "token_budget": token_budget}, actor, None
        )
        try:
            self._check_verb_budget(token_budget)
            required_watermark = self._store.knowledge_high_watermark()
            snapshot = self._snapshot(required_watermark)
            for endpoint in (from_id, to_id):
                if endpoint not in snapshot.nodes:
                    raise NodeNotFound(f"node {endpoint!r} is absent from the active projection")
            outcome = snapshot.relational.shortest_path(from_id, to_id)
            edges = tuple(
                SubtreeEdge(source=link.source, target=link.target, relation=link.relation) for link in outcome.edges
            )
            response = self._finalize_estimate(
                PathResponse(
                    **self._read_meta(invocation, snapshot, required_watermark),
                    from_id=from_id,
                    to_id=to_id,
                    status=outcome.status,
                    hops=len(outcome.edges),
                    nodes=outcome.nodes,
                    edges=edges,
                    knowledge_payload_tokens=estimated_tokens_of_payload(
                        {"nodes": list(outcome.nodes), "edges": [edge.model_dump(mode="json") for edge in edges]}
                    )
                    if outcome.nodes
                    else 0,
                )
            )
            if response.estimated_tokens > token_budget:
                # A path is atomic: never truncate it into a dishonest prefix.
                raise MetadataExceedsBudget(
                    f"the path response needs {response.estimated_tokens} tokens over the {token_budget}-token budget"
                )
        except KnowledgeError as error:
            error.audit_event_id = invocation.audit_event_id
            self._finish_failure(invocation, started, error)
            raise
        except Exception as error:
            self._finish_failure(invocation, started, error)
            raise
        self._finish_success(
            invocation,
            started,
            {"from_id": from_id, "to_id": to_id, "status": response.status, "hops": response.hops},
        )
        return response

    def explain(self, node_id: str, *, token_budget: int = 1024, actor: str | None = None) -> ExplainResponse:
        """A relational neighborhood explanation — typed incident links, not a subtree."""
        started = time.monotonic()
        invocation = self._begin("knowledge.explain", {"node_id": node_id, "token_budget": token_budget}, actor, None)
        try:
            self._check_verb_budget(token_budget)
            required_watermark = self._store.knowledge_high_watermark()
            snapshot = self._snapshot(required_watermark)
            node = snapshot.nodes.get(node_id)
            if node is None:
                raise NodeNotFound(f"node {node_id!r} is absent from the active projection")
            neighborhood = snapshot.relational.explain_neighborhood(node_id)
            outgoing = tuple(
                SubtreeEdge(source=link.source, target=link.target, relation=link.relation)
                for link in neighborhood.outgoing
            )
            incoming = tuple(
                SubtreeEdge(source=link.source, target=link.target, relation=link.relation)
                for link in neighborhood.incoming
            )
            relation_counts = dict(neighborhood.relation_counts)
            meta = self._read_meta(invocation, snapshot, required_watermark)
            truncated = False
            while True:
                response = self._finalize_estimate(
                    ExplainResponse(
                        **meta,
                        node=self._node_view(node),
                        outgoing=outgoing,
                        incoming=incoming,
                        relation_counts=relation_counts,
                        truncated=truncated,
                        knowledge_payload_tokens=estimated_tokens_of_payload(
                            {
                                "incoming": [edge.model_dump(mode="json") for edge in incoming],
                                "outgoing": [edge.model_dump(mode="json") for edge in outgoing],
                            }
                        ),
                    )
                )
                if response.estimated_tokens <= token_budget:
                    break
                if not incoming and not outgoing:
                    raise MetadataExceedsBudget("mandatory metadata exceeds the explain budget")
                # Deterministic truncation: drop from the tail of the longer
                # list; ties drop an incoming edge first.
                if len(incoming) >= len(outgoing) and incoming:
                    incoming = incoming[:-1]
                else:
                    outgoing = outgoing[:-1]
                truncated = True
        except KnowledgeError as error:
            error.audit_event_id = invocation.audit_event_id
            self._finish_failure(invocation, started, error)
            raise
        except Exception as error:
            self._finish_failure(invocation, started, error)
            raise
        self._finish_success(
            invocation,
            started,
            {
                "node_id": node_id,
                "incoming": len(response.incoming),
                "outgoing": len(response.outgoing),
                "truncated": response.truncated,
            },
        )
        return response

    def affected(
        self,
        node_id: str,
        *,
        depth: int = 2,
        max_nodes: int = 256,
        token_budget: int = 1024,
        actor: str | None = None,
    ) -> AffectedResponse:
        """Reverse dependency walk: the nodes that depend on *node_id* (bounded, typed)."""
        started = time.monotonic()
        invocation = self._begin(
            "knowledge.affected",
            {"node_id": node_id, "depth": depth, "max_nodes": max_nodes, "token_budget": token_budget},
            actor,
            None,
        )
        try:
            self._check_verb_budget(token_budget)
            required_watermark = self._store.knowledge_high_watermark()
            snapshot = self._snapshot(required_watermark)
            if node_id not in snapshot.nodes:
                raise NodeNotFound(f"node {node_id!r} is absent from the active projection")
            report = snapshot.relational.affected(node_id, depth=depth, max_nodes=max_nodes)
            hits = tuple(
                AffectedNode(node_id=hit.node_id, depth=hit.depth, relation=hit.relation, via=hit.via)
                for hit in report.hits
            )
            meta = self._read_meta(invocation, snapshot, required_watermark)
            truncated = False
            while True:
                response = self._finalize_estimate(
                    AffectedResponse(
                        **meta,
                        node_id=node_id,
                        depth=depth,
                        affected=hits,
                        guards_hit=report.guards_hit,
                        truncated=truncated,
                        knowledge_payload_tokens=estimated_tokens_of_payload(
                            {"affected": [hit.model_dump(mode="json") for hit in hits]}
                        )
                        if hits
                        else 0,
                    )
                )
                if response.estimated_tokens <= token_budget:
                    break
                if not hits:
                    raise MetadataExceedsBudget("mandatory metadata exceeds the affected budget")
                hits = hits[:-1]
                truncated = True
        except KnowledgeError as error:
            error.audit_event_id = invocation.audit_event_id
            self._finish_failure(invocation, started, error)
            raise
        except Exception as error:
            self._finish_failure(invocation, started, error)
            raise
        self._finish_success(
            invocation,
            started,
            {"node_id": node_id, "affected": len(response.affected), "truncated": response.truncated},
        )
        return response

    def god_nodes(self, *, limit: int = 10, token_budget: int = 1024, actor: str | None = None) -> GodNodesResponse:
        """The top hub nodes by measured graph degree — deterministic and bounded."""
        started = time.monotonic()
        invocation = self._begin("knowledge.god_nodes", {"limit": limit, "token_budget": token_budget}, actor, None)
        try:
            self._check_verb_budget(token_budget)
            required_watermark = self._store.knowledge_high_watermark()
            snapshot = self._snapshot(required_watermark)
            ranked = snapshot.relational.god_nodes(limit=limit)
            nodes = tuple(
                GodNode(
                    node_id=node_id,
                    summary=_redacted_content(
                        str(snapshot.nodes[node_id].get("label") or node_id), max_length=_MAX_SUMMARY_LENGTH
                    )
                    if node_id in snapshot.nodes
                    else node_id,
                    degree=degree,
                )
                for node_id, degree in ranked
            )
            meta = self._read_meta(invocation, snapshot, required_watermark)
            truncated = False
            while True:
                response = self._finalize_estimate(
                    GodNodesResponse(
                        **meta,
                        limit=limit,
                        nodes=nodes,
                        truncated=truncated,
                        knowledge_payload_tokens=estimated_tokens_of_payload(
                            {"nodes": [node.model_dump(mode="json") for node in nodes]}
                        )
                        if nodes
                        else 0,
                    )
                )
                if response.estimated_tokens <= token_budget:
                    break
                if not nodes:
                    raise MetadataExceedsBudget("mandatory metadata exceeds the god_nodes budget")
                nodes = nodes[:-1]
                truncated = True
        except KnowledgeError as error:
            error.audit_event_id = invocation.audit_event_id
            self._finish_failure(invocation, started, error)
            raise
        except Exception as error:
            self._finish_failure(invocation, started, error)
            raise
        self._finish_success(
            invocation, started, {"limit": limit, "nodes": len(response.nodes), "truncated": response.truncated}
        )
        return response

    # ----------------------------------------------------------------- mutations

    def _assert_publish_capacity(self, node: Node, invocation: Invocation, started: float) -> None:
        """Fail closed when this write would push the published graph past its cap.

        F-3: ``log_event`` used to grow the store without bound while every
        published artifact is capped — enough writes made every repair rebuild
        fail and the read model wedged permanently. The guard prices the
        write with the store's conservative estimate and refuses it *before*
        the commit, as a typed :class:`PublishCapacityExceeded` carrying the
        estimate and the cap; the refusal itself is an audited invocation
        (exactly one final failure audit, spec 7).
        """
        payload_bytes = len(canonical_json(storage_payload(node.model_dump(mode="python"))).encode("utf-8"))
        estimate = self._store.estimate_publish_bytes(extra_payload_bytes=payload_bytes, extra_nodes=1, extra_edges=1)
        if estimate <= self._publish_capacity_bytes:
            return
        error = PublishCapacityExceeded(
            f"log_event refused: the estimated published graph would reach {estimate} bytes, over the "
            f"publish capacity guard at {self._publish_capacity_bytes} bytes "
            f"(per-artifact cap {self._artifact_cap_bytes} bytes). Retire nodes or restore a smaller backup "
            "before writing more; see docs/recovery/sub41-flow-core-fixes.md"
        )
        self._audit.begin(invocation)
        receipt = self._audit.complete(
            invocation.invocation_id,
            failure_outcome(invocation, started, error),
        )
        if receipt.status != "failure":  # pragma: no cover - defensive
            raise StoreError(
                f"publish-capacity refusal for invocation {invocation.invocation_id!r} recorded {receipt.status!r}"
            )
        raise error

    def log_event(
        self,
        node: Node,
        *,
        actor: str | None = None,
        idempotency_key: str | None = None,
        expected_version: int | None = None,
        _auto_review: bool = True,
    ) -> WriteReceipt:
        """Record structured content as a node upsert through ``store.commit``.

        Disk-mode: the write lands immediately; afterwards the mandatory
        synchronous auto-review verifies the round-trip and scans the stored
        content. A reject is compensated append-only (restore the prior
        revision, or retire a node the rejected write created) and surfaced
        as a typed :class:`AutoReviewRejected`. ``_auto_review=False`` is the
        internal batch-apply seam (the extraction engine reviews the whole
        submission once — per-node reviews would duplicate it).
        """
        started = time.monotonic()
        actor = actor or self._default_actor
        event = Event(
            kind=EventKind.NODE_UPSERT,
            node_id=node.node_id,
            domain=node.domain,
            node=node,
            source_version_id=node.source_version_id,
            actor=actor,
        )
        invocation = Invocation.create(
            "knowledge.log_event",
            request_hash=self._request_hash(event.model_dump(mode="json")),
            actor=actor,
            idempotency_key=idempotency_key,
        )
        self._assert_publish_capacity(node, invocation, started)
        review = _auto_review and not self._current_manual_gates()
        prior_version = expected_version
        if review and prior_version is None:
            existing = self._store.current_node(node.node_id)
            prior_version = existing.version if existing is not None else None

        def _review(receipt: Any) -> dict[str, Any] | None:
            if not review:
                return None
            return self._review_node_write(
                operation="knowledge.log_event",
                node_id=node.node_id,
                # A replay wrote nothing: the content check ran on the
                # original write; re-verifying existence and version is the
                # honest round-trip (a fresh node object's volatile fields —
                # e.g. created_at — must not fail the stored content).
                expected_fingerprint=None if receipt.idempotent_replay else content_fingerprint(node),
                expected_version=receipt.node_version,
                prior_version=prior_version,
                actor=actor,
                invocation_id=invocation.invocation_id,
            )

        return self._store.commit(event, invocation=invocation, expected_version=expected_version, post_write=_review)

    def _review_node_write(
        self,
        *,
        operation: str,
        node_id: str,
        expected_fingerprint: str | None,
        expected_version: int | None,
        prior_version: int | None,
        actor: str,
        invocation_id: str,
    ) -> dict[str, Any]:
        """The mandatory post-write review: round-trip + badness scan.

        Runs inside the write's audit boundary (``store.commit(post_write=…)``):
        a pass verdict's references ride the write's single final audit; a
        reject compensates the write append-only and raises the typed
        rejection — ``failure_outcome`` records the verdict (and the
        compensation event id) from the error's ``audit_references``.
        """
        verdict, _ = _lazy_attr("review_node_write")(
            self._store,
            operation=operation,
            node_id=node_id,
            expected_fingerprint=expected_fingerprint,
            expected_version=expected_version,
        )
        if verdict.verdict == "pass":
            return {"auto_review": verdict.as_references()}
        compensation_id: str | None = None
        try:
            compensation = _lazy_attr("compensate_node_write")(
                self._store,
                node_id=node_id,
                prior_version=prior_version,
                actor=actor,
                idempotency_key=f"auto-review:{invocation_id}",
            )
            compensation_id = compensation.domain_event_id
        except StoreError:
            pass  # the failure audit names the verdict; never mask the reject
        raise _lazy_attr("AutoReviewRejected")(
            f"auto-review rejected the {operation} write of {node_id!r}: {', '.join(verdict.reasons)}",
            reasons=verdict.reasons,
            audit_references={"auto_review": {**verdict.as_references(), "compensation_event_id": compensation_id}},
        )

    def _refuse_write(self, operation: str, payload: Any, actor: str | None, error: StoreError) -> None:
        """Journal one audited refusal of a write rejected before it lands."""
        invocation = self._begin(operation, payload, actor, None)
        started = time.monotonic()
        self._finish_failure(invocation, started, error)
        error.audit_event_id = invocation.audit_event_id  # type: ignore[attr-defined]

    def _prescan_evidence(self, evidence: Evidence, actor: str) -> None:
        """Refuse bad evidence before it lands (the frozen event model has no
        evidence-retraction verb, so pre-write refusal is the fail-closed)."""
        reasons = _lazy_attr("scan_value")(
            {
                "evidence_id": evidence.evidence_id,
                "source_uri": evidence.source_uri,
                "independence_key": evidence.independence_key,
                "context_tags": list(evidence.context_tags),
            }
        )
        if not reasons:
            return
        verdict = _lazy_attr("AutoReviewVerdict")(
            operation="knowledge.record_outcome",
            target=evidence.evidence_id,
            verdict="reject",
            reasons=reasons,
            roundtrip_ok=False,
        )
        error = _lazy_attr("AutoReviewRejected")(
            f"auto-review rejected the evidence write for {evidence.node_id!r}: {', '.join(reasons)}",
            reasons=reasons,
            audit_references={"auto_review": verdict.as_references()},
        )
        self._refuse_write("knowledge.record_outcome", evidence.model_dump(mode="json"), actor, error)
        raise error

    def record_outcome(
        self,
        evidence: Evidence,
        *,
        actor: str | None = None,
        idempotency_key: str | None = None,
    ) -> WriteReceipt:
        """Append one outcome evidence item through ``store.commit``.

        Disk-mode: the frozen event model has no evidence-retraction verb, so
        the badness scan refuses bad evidence *before* the write (fail
        closed, one audited refusal); after the commit the round-trip
        verifies the row landed.
        """
        actor = actor or self._default_actor
        if not self._current_manual_gates():
            self._prescan_evidence(evidence, actor)
        event = Event(
            kind=EventKind.EVIDENCE_APPEND,
            node_id=evidence.node_id,
            domain=self._evidence_domain(evidence),
            evidence=evidence,
            source_version_id=evidence.source_version_id,
            actor=actor,
        )
        invocation = Invocation.create(
            "knowledge.record_outcome",
            request_hash=self._request_hash(event.model_dump(mode="json")),
            actor=actor,
            idempotency_key=idempotency_key,
        )

        def _review(_receipt: Any) -> dict[str, Any] | None:
            if self._current_manual_gates():
                return None
            landed = self._store.get_evidence(evidence.evidence_id) is not None
            verdict = _lazy_attr("AutoReviewVerdict")(
                operation="knowledge.record_outcome",
                target=evidence.evidence_id,
                verdict="pass" if landed else "reject",
                reasons=() if landed else ("roundtrip:evidence-missing",),
                roundtrip_ok=landed,
            )
            if landed:
                return {"auto_review": verdict.as_references()}
            raise _lazy_attr("AutoReviewRejected")(
                f"auto-review could not read back evidence {evidence.evidence_id!r}",
                reasons=("roundtrip:evidence-missing",),
                audit_references={"auto_review": verdict.as_references()},
            )

        return self._store.commit(event, invocation=invocation, post_write=_review)

    def _evidence_domain(self, evidence: Evidence):
        node = self._store.current_node(evidence.node_id)
        if node is None:
            raise NodeNotFound(f"evidence target {evidence.node_id!r} does not exist")
        return node.domain

    # ---------------------------------------------------------------- lifecycle

    def _meta_after(self, audit_event_id: str) -> dict[str, Any]:
        """Audit/projection metadata for a lifecycle response.

        A lifecycle call can move the knowledge watermark, so the metadata
        names the generation that actually covers the change: the stale-read
        repair path runs once. If even that repair cannot produce a readable
        generation the response is marked ``stale=True`` instead of failing a
        write that already committed.

        W16 (SUB-137): the metadata only ever reads two manifest fields, so
        coverage is answered at manifest level — same coverage checks as
        ``_try_snapshot`` (watermark bounds, projection version, the F-2
        lying-manifest guard) plus the same validation gate (verdict-cached,
        so ~1ms for a just-published generation) — without parsing graph.json
        or building a traversal. The full snapshot build stays on the
        content-serving read path.
        """
        required = self._store.knowledge_high_watermark()
        meta = self._meta_from_active_manifest(audit_event_id, required)
        if meta is not None:
            return meta
        with self._repair_lock:
            # Re-check under the lock: a concurrent repair may have covered it.
            meta = self._meta_from_active_manifest(audit_event_id, required)
            if meta is None and time.monotonic() >= self._repair_unavailable_until:
                # A busy peer is fine here: this path assembles best-effort
                # metadata and never claims coverage; reads that need the
                # projection itself wait for the peer in ``_snapshot``.
                busy_peer = self._repair_projection_once()
                meta = self._meta_from_active_manifest(audit_event_id, required)
                if meta is None:
                    if not busy_peer:
                        self._repair_unavailable_until = time.monotonic() + self._repair_cooldown_seconds
                else:
                    self._repair_unavailable_until = 0.0
        if meta is None:
            return {
                "audit_event_id": audit_event_id,
                "projection_version": self._store.projection_version(),
                "required_knowledge_watermark": required,
                "source_knowledge_high_watermark": required,
                "stale": True,
            }
        return meta

    def _meta_from_active_manifest(self, audit_event_id: str, required: int) -> dict[str, Any] | None:
        """The covering-generation metadata, or None when the active
        projection does not verifiably cover *required* (same refusal
        conditions as ``_try_snapshot``, minus the graph parse)."""
        manifest = self._projector.active_manifest()
        generation = self._projector.active_generation_dir()
        if manifest is None or generation is None:
            return None
        manifest_watermark = int(manifest.get("source_knowledge_high_watermark", -1))
        store_watermark = self._store.knowledge_high_watermark()
        if manifest_watermark > store_watermark:
            return None  # F-2: a manifest ahead of the store is lying
        if manifest_watermark < required:
            return None
        if manifest.get("projection_version") != self._store.projection_version():
            return None
        if not self._validator.validate(generation, manifest).ok:
            return None
        return {
            "audit_event_id": audit_event_id,
            "projection_version": str(manifest["projection_version"]),
            "required_knowledge_watermark": required,
            "source_knowledge_high_watermark": manifest_watermark,
            "stale": False,
        }

    @staticmethod
    def _map_lifecycle_error(error: BaseException) -> KnowledgeError:
        """Map the Task 5/6 store errors onto the knowledge error taxonomy."""
        if isinstance(error, KnowledgeError):
            return error
        if isinstance(error, _lazy_attr("UnknownNodeError")):
            return NodeNotFound(str(error))
        if isinstance(error, (_lazy_attr("ReviewUnknownNode"), ImprovementUnknownNode)):
            return NodeNotFound(str(error))
        if isinstance(error, ProposalValidationError):
            return InvalidProposal(str(error))
        if isinstance(error, ApprovalRequired):
            return ApprovalRequiredError(str(error))
        if isinstance(error, RegressionGateFailure):
            return RegressionGateError(str(error))
        if isinstance(error, UnknownImprovement):
            return ImprovementNotFound(str(error))
        if isinstance(error, _lazy_attr("UnknownRelearn")):
            return UnknownRelearnError(str(error))
        if isinstance(error, _lazy_attr("OperatorDecisionRequired")):
            return OperatorDecisionRequiredError(str(error))
        if isinstance(error, _lazy_attr("MixedSourceVersions")):
            return MixedSourceVersionsError(str(error))
        if isinstance(error, _lazy_attr("BackupUnavailable")):
            return LifecycleError(f"backup unavailable: {error}")
        return LifecycleError(f"{type(error).__name__}: {error}")

    def _audit_lifecycle_failure(
        self,
        operation: str,
        payload: Any,
        actor: str | None,
        error: BaseException,
        started: float,
    ) -> KnowledgeError:
        """Close a failed lifecycle invocation with exactly one final audit."""
        typed = self._map_lifecycle_error(error)
        invocation = self._begin(operation, payload, actor, None)
        typed.audit_event_id = invocation.audit_event_id
        self._finish_failure(invocation, started, typed)
        return typed

    def _result_node_from_node(self, node: Node) -> ResultNode:
        """A contract result row built from a domain node (review responses)."""
        return ResultNode(
            node_id=node.node_id,
            summary=_redacted_content(node.summary or node.node_id, max_length=_MAX_SUMMARY_LENGTH),
            domain=node.domain.value,
            kind=node.kind.value,
            version=node.version,
            confidence=score_text(node.scores.confidence),
            p=score_text(node.scores.p),
        )

    def _assessment_event(self, node_id: str, assessment: Any, *, at: datetime) -> tuple[Event | None, int | None]:
        """The node revision that materializes the assessment, or ``None``.

        ``evaluate`` is one of the three score-moving tools (relearn contract):
        the frozen P/M/E vector is written as a new immutable revision. An
        unchanged vector writes nothing, so repeated evaluations cannot inflate
        the revision history.
        """
        node = self._store.current_node(node_id)
        if node is None:
            raise _lazy_attr("UnknownNodeError")(f"unknown node {node_id!r}")
        current = node.scores
        updated = current.model_copy(
            update={
                "p": assessment.p,
                "m": assessment.m,
                "e": assessment.e,
                "uncertainty": assessment.overall_uncertainty,
                "confidence": Decimal(1) - assessment.overall_uncertainty,
                "professional_level": assessment.professional_level,
                "selected_m_bin": assessment.selected_m_bin,
            }
        )
        unchanged = (
            quantize_score(updated.p),
            quantize_score(updated.m),
            quantize_score(updated.e),
            quantize_score(updated.uncertainty),
            quantize_score(updated.confidence),
            updated.professional_level,
            updated.selected_m_bin,
        ) == (
            current.p,
            current.m,
            current.e,
            current.uncertainty,
            current.confidence,
            current.professional_level,
            current.selected_m_bin,
        )
        if unchanged:
            return None, None
        event = Event(
            kind=EventKind.NODE_UPSERT,
            node_id=node_id,
            domain=node.domain,
            node=node.model_copy(update={"scores": updated, "updated_at": at}),
            source_version_id=node.source_version_id,
            occurred_at=at,
            payload={"evaluate": assessment.to_contract_dict()},
        )
        return event, node.version

    # ------------------------------------------------------------------ evaluate

    def evaluate(self, request: EvaluateRequest, *, actor: str | None = None) -> EvaluateResponse:
        """Score one node (or a primary plus descendants) and materialize P/M/E.

        Full precision is used for every comparison; only the response carries
        the 12-decimal serialization. Exactly one final audit event closes the
        invocation: the scoring write owns it when scores changed, otherwise
        the read-only audit does.
        """
        started = time.monotonic()
        payload = request.model_dump(mode="json")
        try:
            at = request.at or datetime.now(UTC)
            engine = self._score_engine
            assessment = (
                engine.aggregate_primary(request.node_id, context=request.context_tags, at=at)
                if request.include_descendants
                else engine.score_node(request.node_id, context=request.context_tags, at=at)
            )
            event, expected_version = self._assessment_event(request.node_id, assessment, at=at)
        except (_lazy_attr("UnknownNodeError"), StoreError) as error:
            typed = self._audit_lifecycle_failure("knowledge.evaluate", payload, actor, error, started)
            raise typed from error

        invocation = Invocation.create(
            "knowledge.evaluate",
            request_hash=self._request_hash(payload),
            actor=actor or self._default_actor,
        )
        if event is None:
            self._audit.begin(invocation)
            audit_event_id = invocation.audit_event_id
            self._finish_success(
                invocation,
                started,
                {"node_id": request.node_id, "persisted": False, "level": assessment.professional_level},
            )
        else:
            receipt = self._store.commit(event, invocation=invocation, expected_version=expected_version)
            audit_event_id = receipt.audit_event_id

        data = assessment.to_contract_dict()
        return EvaluateResponse(
            **self._meta_after(audit_event_id),
            node_id=request.node_id,
            p=str(data["p"]),
            m=str(data["m"]),
            e=str(data["e"]),
            u_p=str(data["u_p"]),
            u_m=str(data["u_m"]),
            u_e=str(data["u_e"]),
            overall_uncertainty=str(data["overall_uncertainty"]),
            professional_level=int(data["professional_level"]),
            selected_m_bin=data["selected_m_bin"],
            m_bin_evidence_count=data["m_bin_evidence_count"],
            promotable=bool(data["promotable"]),
            g=str(data["g"]),
            explanations=dict(assessment.explanations),
        )

    # -------------------------------------------------------------------- review

    def review(
        self,
        request: ReviewRequest | str,
        *,
        at: datetime | None = None,
        include_due: bool = False,
        actor: str | None = None,
        idempotency_key: str | None = None,
    ) -> ReviewResponse:
        """Run the deterministic review policy and return its recommendation block.

        The canonical argument is a validated :class:`ReviewRequest`; an adapter
        may instead pass the node id plus keyword arguments, which is exactly
        the tool's argument surface.
        """
        if not isinstance(request, ReviewRequest):
            request = ReviewRequest(node_id=request, at=at, include_due=include_due)
        started = time.monotonic()
        payload = request.model_dump(mode="json")
        try:
            report = self._review_engine.review(
                request.node_id,
                at=request.at,
                actor=actor or self._default_actor,
                idempotency_key=idempotency_key,
            )
        except StoreError as error:
            typed = self._audit_lifecycle_failure("knowledge.review", payload, actor, error, started)
            raise typed from error

        try:
            at = request.at or datetime.now(UTC)
            node = self._store.current_node(request.node_id)
            if node is None:  # pragma: no cover - the engine just read it
                raise NodeNotFound(f"node {request.node_id!r} disappeared during review")
            required = self._store.knowledge_high_watermark()
            block = self._recommendations([self._result_node_from_node(node)], required_watermark=required, at=at)
            due = tuple(self._scheduler.scan_due(at=at)) if request.include_due else ()
            decision = report.decision
            response = ReviewResponse(
                **self._meta_after(report.audit_event_id),
                node_id=report.node_id,
                decision=ReviewDecisionView(
                    current_status=decision.current_status.value,
                    desired_status=decision.desired_status.value,
                    target_status=decision.target_status.value,
                    transitioned=decision.transitioned,
                    qualifying_for_promotion=decision.qualifying_for_promotion,
                    reasons=decision.reasons,
                    blocked_by=decision.blocked_by,
                    policy_version=decision.policy_version,
                ),
                persisted=report.persisted,
                from_version=report.from_version,
                to_version=report.to_version,
                relearn_pending=report.relearn_pending,
                due=tuple(
                    DueReviewView(
                        node_id=candidate.node_id,
                        version=candidate.version,
                        domain=candidate.domain.value,
                        reasons=candidate.reasons,
                        last_review_at=candidate.last_review_at,
                        target_status=(
                            candidate.decision.target_status.value if candidate.decision is not None else None
                        ),
                    )
                    for candidate in due
                ),
                recommendations=block,
            )
        except StoreError as error:
            typed = self._map_lifecycle_error(error)
            typed.audit_event_id = report.audit_event_id
            raise typed from error
        return response

    # ------------------------------------------------------ relearn gate (F-4)

    def relearn_status(self, *, actor: str | None = None) -> RelearnStatus:
        """The relearn gate: state, the pending offer (with its id), the baseline.

        Adapter-facing (F-4): the offer id an approval must name is retrievable
        here. An audited read (knowledge.relearn_status).
        """
        started = time.monotonic()
        invocation = self._begin("knowledge.relearn_status", {}, actor, None)
        try:
            status = self._relearn_engine.status()
        except Exception as error:
            self._finish_failure(invocation, started, error)
            raise
        self._finish_success(invocation, started, {"state": status.state})
        return status

    def offer_relearn(
        self,
        path: str | Path,
        kind: SourceKind = SourceKind.SOUL_CORPUS,
        parser_versions: ParserVersions | None = None,
        *,
        actor: str | None = None,
    ) -> RelearnOffer | None:
        """Detect a source change and emit the deterministic offer (never a mode).

        Adapter-facing (F-4): wraps ``SourceRegistry.detect_change`` — on a
        fingerprint change it records the new source version, the
        :class:`RelearnOffer` and ``RELEARN_PENDING`` in one transaction;
        returns ``None`` when nothing changed. Audited as
        ``knowledge.relearn_offer``.
        """
        versions = parser_versions if parser_versions is not None else _lazy_attr("DEFAULT_PARSER_VERSIONS")
        started = time.monotonic()
        invocation = self._begin("knowledge.relearn_offer", {"path": str(path), "kind": kind.value}, actor, None)
        try:
            offer = self._relearn_engine.offer(path, kind, versions)
        except Exception as error:
            self._finish_failure(invocation, started, error)
            raise
        self._finish_success(
            invocation,
            started,
            {"offer_id": offer.offer_id if offer is not None else None, "relearn_pending": offer is not None},
        )
        return offer

    def preview_relearn(
        self,
        mode: Literal["RESET", "ACCUMULATE"],
        *,
        actor: str | None = None,
    ) -> RelearnPreview:
        """The read-only deterministic preview of one mode against the pending offer.

        Audited as ``knowledge.relearn_preview``; a missing pending offer is a
        typed failure.
        """
        started = time.monotonic()
        invocation = self._begin("knowledge.relearn_preview", {"mode": mode}, actor, None)
        try:
            preview = self._relearn_engine.preview(mode)
        except StoreError as error:
            typed = self._map_lifecycle_error(error)
            typed.audit_event_id = invocation.audit_event_id
            self._finish_failure(invocation, started, typed)
            raise typed from error
        self._finish_success(invocation, started, {"offer_id": preview.offer_id, "mode": preview.mode})
        return preview

    def apply_relearn(
        self,
        mode: Literal["RESET", "ACCUMULATE"],
        approval: RelearnApproval | None,
        *,
        actor: str | None = None,
        idempotency_key: str | None = None,
    ) -> RelearnReceipt:
        """Apply an operator-approved relearn mode against the pending offer.

        Adapter-facing (F-4): the service pre-validates the gate (pending
        offer present, approval matches the offer and the mode) so the typed
        refusal is audited by this service invocation; the engine then runs
        the verified-backup apply and its own audited invocation. A replay
        (``idempotency_key`` of an applied relearn) returns the original
        receipt — the pre-validation skips the gate exactly then, because a
        successful apply clears it.
        """
        started = time.monotonic()
        payload = {"mode": mode, "offer_id": approval.offer_id if approval is not None else None}
        try:
            offer = self._relearn_engine.pending_offer()
            if offer is None and idempotency_key is None:
                raise _lazy_attr("NoPendingRelearn")(
                    "no RELEARN_PENDING offer: relearn is never selected automatically"
                )
            if offer is not None and (approval is None or approval.offer_id != offer.offer_id or approval.mode != mode):
                raise _lazy_attr("OperatorDecisionRequired")(
                    f"mode {mode} for offer {offer.offer_id!r} requires an explicit matching operator approval"
                )
        except _lazy_attr("RelearnError") as error:
            typed = self._audit_lifecycle_failure("knowledge.relearn_apply", payload, actor, error, started)
            raise typed from error
        try:
            return self._relearn_engine.apply(
                mode,
                approval,
                actor=actor or self._default_actor,
                idempotency_key=idempotency_key,
            )
        except _lazy_attr("RelearnError") as error:
            typed = self._audit_lifecycle_failure("knowledge.relearn_apply", payload, actor, error, started)
            raise typed from error

    # ------------------------------------------------------ propose / apply / rollback

    def _prescan_proposal(self, request: Any, actor: str) -> None:
        """Refuse a proposal whose free-text is bad before the event lands."""
        reasons = _lazy_attr("scan_value")(
            {
                "rationale": request.rationale,
                "diff": [operation.model_dump(mode="json") for operation in request.diff],
            }
        )
        if not reasons:
            return
        verdict = _lazy_attr("AutoReviewVerdict")(
            operation="knowledge.propose_improvement",
            target=request.node_id,
            verdict="reject",
            reasons=reasons,
            roundtrip_ok=False,
        )
        error = _lazy_attr("AutoReviewRejected")(
            f"auto-review rejected the proposal for {request.node_id!r}: {', '.join(reasons)}",
            reasons=reasons,
            audit_references={"auto_review": verdict.as_references()},
        )
        self._refuse_write("knowledge.propose_improvement", request.model_dump(mode="json"), actor, error)
        raise error

    def propose_improvement(
        self,
        request: ProposeImprovementRequest | None = None,
        *,
        node_id: str | None = None,
        diff: tuple[Any, ...] | list[Any] | None = None,
        rationale: str | None = None,
        base_version: int | None = None,
        at: datetime | None = None,
        actor: str | None = None,
        idempotency_key: str | None = None,
    ) -> ProposalResponse:
        """Persist one structured diff proposal (zero knowledge weight)."""
        if not isinstance(request, ProposeImprovementRequest):
            if node_id is None or diff is None or rationale is None:
                raise InvalidProposal("propose_improvement requires node_id, diff and rationale")
            request = ProposeImprovementRequest(
                node_id=node_id,
                diff=tuple(diff),
                rationale=rationale,
                base_version=base_version,
                at=at,
            )
        started = time.monotonic()
        payload = request.model_dump(mode="json")
        actor = actor or self._default_actor
        if not self._current_manual_gates():
            # Disk-mode: the proposal event itself is a write; scan its
            # free-text (rationale + diff values) before it lands. The graph
            # mutation it describes is reviewed again at apply time.
            self._prescan_proposal(request, actor)
        try:
            record = propose(
                self._store,
                node_id=request.node_id,
                diff=request.diff,
                rationale=request.rationale,
                base_version=request.base_version,
                actor=actor,
                at=request.at,
                idempotency_key=idempotency_key,
            )
        except StoreError as error:
            typed = self._audit_lifecycle_failure("knowledge.propose_improvement", payload, actor, error, started)
            raise typed from error
        try:
            meta = self._meta_after(record.audit_event_id)
        except StoreError as error:  # pragma: no cover - projection repair failure
            typed = self._map_lifecycle_error(error)
            typed.audit_event_id = record.audit_event_id
            raise typed from error
        return ProposalResponse(
            **meta,
            proposal=record.proposal,
            domain_event_id=record.domain_event_id,
            audit_event_seq=record.audit_event_seq,
            node_version=record.node_version,
            knowledge_seq=record.knowledge_seq,
        )

    def _review_apply(self, applied: Node, from_version: int, domain: Any, actor: str) -> dict[str, Any] | None:
        """The apply's post-write review hook (runs inside the apply's audit
        boundary): pass → verdict references on the success audit; reject →
        compensate (restore the exact pre-apply content) and raise, so the
        failure audit carries the verdict and the compensation event id."""
        if self._current_manual_gates():
            return None
        verdict, _ = _lazy_attr("review_node_write")(
            self._store,
            operation="knowledge.apply_improvement",
            node_id=applied.node_id,
            expected_fingerprint=content_fingerprint(applied),
            expected_version=domain.node_version,
        )
        if verdict.verdict == "pass":
            return {"auto_review": verdict.as_references()}
        compensation = rollback_improvement(
            self._store,
            node_id=applied.node_id,
            to_version=from_version,
            actor=actor,
            idempotency_key=f"auto-review:apply:{applied.node_id}:{from_version}",
        )
        raise _lazy_attr("AutoReviewRejected")(
            f"auto-review rejected the apply on {applied.node_id!r}: {', '.join(verdict.reasons)}",
            reasons=verdict.reasons,
            audit_references={
                "auto_review": {**verdict.as_references(), "compensation_event_id": compensation.domain_event_id}
            },
        )

    def apply_improvement(
        self,
        request: ApplyImprovementRequest | str | None = None,
        *,
        proposal_id: str | None = None,
        approval: Any = None,
        at: datetime | None = None,
        actor: str | None = None,
        idempotency_key: str | None = None,
    ) -> ImprovementResponse:
        """Apply a proposal: approval and regression gate run before any write.

        Accepts a validated :class:`ApplyImprovementRequest`, a bare proposal id,
        or the tool's keyword arguments.
        """
        if not isinstance(request, ApplyImprovementRequest):
            resolved = proposal_id if proposal_id is not None else request
            if resolved is None:
                raise InvalidProposal("apply_improvement requires a proposal_id")
            request = ApplyImprovementRequest(proposal_id=resolved, approval=approval, at=at)
        started = time.monotonic()
        payload = request.model_dump(mode="json")
        actor = actor or self._default_actor

        try:
            proposal = get_proposal(self._store, request.proposal_id)
            if proposal is None:
                raise UnknownImprovement(f"no proposal {request.proposal_id!r} in the event log")
            effective_approval = request.approval
            if not self._current_manual_gates() and effective_approval is None:
                # Disk-mode: no human approval queue. The deterministic
                # post-write auto-review (wired as the apply's post_write
                # hook) is the gate; the synthesized record keeps the
                # engine's audit trail honest about who authorized the apply.
                effective_approval = ApprovalRecord(
                    proposal_id=proposal.proposal_id,
                    approved_by="auto-review",
                    decision="approved",
                    decided_at=request.at or datetime.now(UTC),
                )
            receipt = apply_improvement(
                self._store,
                proposal,
                approval=effective_approval,
                at=request.at,
                actor=actor,
                idempotency_key=idempotency_key,
                post_write=lambda applied, from_version, domain: self._review_apply(
                    applied, from_version, domain, actor
                ),
            )
        except _lazy_attr("AutoReviewRejected"):
            # Already audited by the apply invocation's failure audit — never
            # journal a second one.
            raise
        except StoreError as error:
            typed = self._audit_lifecycle_failure("knowledge.apply_improvement", payload, actor, error, started)
            raise typed from error
        try:
            meta = self._meta_after(receipt.audit_event_id)
        except StoreError as error:  # pragma: no cover - projection repair failure
            typed = self._map_lifecycle_error(error)
            typed.audit_event_id = receipt.audit_event_id
            raise typed from error
        return ImprovementResponse(
            **meta,
            proposal_id=receipt.proposal_id,
            node_id=receipt.node_id,
            from_version=receipt.from_version,
            to_version=receipt.to_version,
            status=receipt.status,
            content_sha256=receipt.content_sha256,
            idempotent_replay=receipt.idempotent_replay,
            domain_event_id=receipt.domain_event_id,
            audit_event_seq=receipt.audit_event_seq,
            node_version=receipt.node_version,
            knowledge_seq=receipt.knowledge_seq,
        )

    def _guard_rollback_noop(self, node_id: str, to_version: int | None) -> None:
        """Refuse a rollback that cannot change content (final flow audit F-6).

        Rolling back to the current version — or, target-less, when the most
        recent apply's base revision already equals the current content — used
        to append an identical-content revision whose only effect was flipping
        ``lifecycle_status`` to ``rollback``. That is a dishonest no-op: the
        guard raises a typed error instead. ``None`` targets with no applied
        improvement and unknown nodes fall through to the engine's own typed
        errors.
        """
        current = self._store.current_node(node_id)
        if current is None:
            return
        target_version = to_version
        if target_version is None:
            with self._store.read() as conn:
                rows = conn.execute(
                    "SELECT payload_json FROM event_log WHERE kind = 'domain' AND node_id = ? ORDER BY event_seq DESC",
                    (node_id,),
                ).fetchall()
            for row in rows:
                data = (json.loads(str(row["payload_json"])).get("payload") or {}).get("improvement_apply")
                if isinstance(data, dict) and data.get("from_version") is not None:
                    target_version = int(data["from_version"])
                    break
            if target_version is None:
                return  # the engine raises UnknownImprovement
        with self._store.read() as conn:
            row = conn.execute(
                "SELECT payload_json FROM node_revision WHERE node_id = ? AND version = ?",
                (node_id, target_version),
            ).fetchone()
        if row is None:
            return  # the engine raises UnknownImprovement
        target = Node.model_validate(json.loads(str(row["payload_json"])))
        if content_fingerprint(target) == content_fingerprint(current):
            raise LifecycleError(
                f"rollback of node {node_id!r} to version {target_version} would leave the content unchanged "
                f"(current version {current.version}); nothing to roll back"
            )

    def rollback(
        self,
        request: RollbackRequest | None = None,
        *,
        node_id: str | None = None,
        to_version: int | None = None,
        relearn_id: str | None = None,
        at: datetime | None = None,
        actor: str | None = None,
        idempotency_key: str | None = None,
    ) -> RollbackResponse:
        """Roll back one improvement revision *or* one relearn apply.

        Accepts a validated :class:`RollbackRequest` or the tool's keyword
        arguments; exactly one rollback target must be supplied.
        """
        if not isinstance(request, RollbackRequest):
            try:
                request = RollbackRequest(
                    node_id=node_id,
                    to_version=to_version,
                    relearn_id=relearn_id,
                    at=at,
                )
            except ValidationError as error:
                raise InvalidProposal(f"rollback request is invalid: {error}") from error
        started = time.monotonic()
        payload = request.model_dump(mode="json")
        operation = "knowledge.rollback"
        try:
            if request.relearn_id is not None:
                relearn_receipt = self._relearn_engine.rollback(request.relearn_id, actor=actor or self._default_actor)
                try:
                    meta = self._meta_after(relearn_receipt.audit_event_id)
                except StoreError as error:  # pragma: no cover - projection repair failure
                    typed = self._map_lifecycle_error(error)
                    typed.audit_event_id = relearn_receipt.audit_event_id
                    raise typed from error
                return RollbackResponse(
                    **meta,
                    kind="relearn",
                    relearn_id=relearn_receipt.relearn_id,
                    status="restored",
                    restored_db_sha256=relearn_receipt.restored_db_sha256,
                    verified=relearn_receipt.verified,
                )
            assert request.node_id is not None  # RollbackRequest guarantees one target
            self._guard_rollback_noop(request.node_id, request.to_version)
            receipt = rollback_improvement(
                self._store,
                node_id=request.node_id,
                to_version=request.to_version,
                actor=actor or self._default_actor,
                at=request.at,
                idempotency_key=idempotency_key,
            )
        except KnowledgeError as error:
            typed = self._audit_lifecycle_failure(operation, payload, actor, error, started)
            raise typed from error
        except StoreError as error:
            typed = self._audit_lifecycle_failure(operation, payload, actor, error, started)
            raise typed from error
        try:
            meta = self._meta_after(receipt.audit_event_id)
        except StoreError as error:  # pragma: no cover - projection repair failure
            typed = self._map_lifecycle_error(error)
            typed.audit_event_id = receipt.audit_event_id
            raise typed from error
        return RollbackResponse(
            **meta,
            kind="improvement",
            node_id=receipt.node_id,
            from_version=receipt.from_version,
            to_version=receipt.to_version,
            status=receipt.status,
            content_sha256=receipt.content_sha256,
            idempotent_replay=receipt.idempotent_replay,
            domain_event_id=receipt.domain_event_id,
            audit_event_seq=receipt.audit_event_seq,
            node_version=receipt.node_version,
            knowledge_seq=receipt.knowledge_seq,
        )
