# Task 3 report — Deterministic Seed Import and Atomic Graph Projection

Plan: `docs/superpowers/plans/2026-10-24-superpower-knowledge-soul.md:99-129`
Brief: `.superpowers/sdd/2026-10-24-superpower-knowledge-soul/task-3-brief.md`
Baseline commit: `2393048` (Task 2 complete) · Branch: `feature/superpower-knowledge-soul`
Commit: `feat: project versioned knowledge into graphify` (this report ships inside it)
Spec: `docs/superpowers/specs/2026-10-24-superpower-knowledge-soul-design.md` §7 (event/projection flow), §13.5 (deterministic generation), §4 (no-AI boundary)

## 1. Outcome

Task 3 is complete. The deterministic markdown fragment generator (adapter
A1), the Graphify adapter boundary, the structured seed importer, the
content-hash fragment cache, the doc-change watcher (adapter A2), the single
serialized projector with content-addressed generations and atomic `CURRENT`
activation (adapter A3), and the fail-closed read-model validator (adapter
A4) exist. All 35 Task-3 matrix rows have passing named contract tests; 34
rows count as verified (row 23's residual stays with Task 9). Verified
adopted coverage moved from 0/40 to **34/40 (85%)**, recorded in
`docs/research/graphify-feature-matrix.md` (the only matrix edit: Task-3
rows flipped to `yes`, the coverage line, and the Task-3 verification note).
No spec, plan, ADR, Hermes file or host corpus file was modified. No new
dependency; no model/provider code path became reachable (the Task 1 static
forbidden-import scan covers all six new modules and stays green).

## 2. Files created

| File | Content |
|---|---|
| `src/soul_knowledge/fragment_generator.py` | `FragmentGenerator` (pinned `("markdown",)` grammar; heading/wikilink parsing; CRLF→LF + NFC normalization; truncation stamps `partial`); `file_scoped_id` built on Graphify's own `make_id` recipe so ids survive `build_from_json`'s re-derivation; `FRAGMENT_GENERATOR_VERSION`, `FRAGMENT_PROMPT_FINGERPRINT` |
| `src/soul_knowledge/graphify_adapter.py` | `GraphifyAdapter`: `generate_fragment(nodes, edges)` and `fragment_from_markdown` through `validate_semantic_fragment` → `sanitize_semantic_fragment` → `validate_extraction`; `validate_extraction_strict` (build gate, zero dangling tolerance); `merge_fragments`/`replace_file_tier` (per-file provenance); `build_graph(directed=True, dedup=False)`; `partition` with pinned partitioner/hub policy (env override scrubbed); `community_signatures`, `cohesion_by_signature`, `god_nodes`, `load_graph` (pinned loader), `multigraph_probe`; `CONFIDENCE_BY_RELATION`/`CONFIDENCE_SCORE`; `ACCEPTED_SCHEMA_VERSIONS={1}` |
| `src/soul_knowledge/importer.py` | `SeedImporter.import_file(path, *, domain, source_uri, source_scope=None) -> ImportReceipt` (explicit domain mapping enforced; roots materialized once; import-scoped idempotency keys; unresolved wikilinks reported, resolved deterministically on re-import); `import_directory` with a root-anchored, content-hashed incremental manifest; `DEFAULT_PARSER_VERSIONS` |
| `src/soul_knowledge/projection.py` | `GraphProjector.rebuild/repair_if_stale`, `hold_lock` (non-blocking flock single-writer), `_knowledge_events` replay at a fixed watermark, extraction assembly with retire/removal and relation dedupe, strict build gate, shrink guard, content-addressed generations, manifest (schema/partitioner/hub-policy/generator/hashes/watermark, no dates), idempotent fsynced artifact writer, CAS activation (`StalePublicationError`), atomic `CURRENT` swap; `FragmentCache` (content+relpath keys, version-pinned namespace, prune); `ProjectionReceipt` |
| `src/soul_knowledge/read_model_validator.py` | `ReadModelValidator.validate(generation_dir, manifest) -> ValidationReport`: manifest binding + artifact hash agreement, unknown schema fails closed, unknown top-level keys, strict endpoints, file_type/confidence vocabularies, junk-node classifier (blank label, path-shaped id, unsanitized rationale/concept tier, missing provenance), absolute-path and secret-shape scans, pinned-loader round-trip |
| `src/soul_knowledge/source_watcher.py` | `SourceWatcher.poll() -> list[SourceChange]`: content-hash diff against a root-anchored snapshot, atomic persist, `on_change` drives the deterministic update pipeline (no `needs_update` flag) |
| `tests/test_fragment_generator.py` | 7 tests (matrix rows 1, 2, 3, 16 + determinism/EOL/truncation) |
| `tests/test_importer.py` | 7 tests (explicit domain mapping, seven roots, provenance, idempotency, stable ids, relation integrity/unresolved links, row 10 manifest) |
| `tests/test_projection.py` | 31 tests (publication, cache rows 4–9, watch rows 11–13, invariance row 14, build gate row 17, provenance row 18, shrink row 19, dedup row 20, activation rows 23–24 + crash/torn/out-of-order probes, communities rows 26–31, report row 32, HTML row 35, watermark rejection, audit-only stability, fixed-watermark rebuild, recovery hook) |
| `tests/test_read_model_validator.py` | 12 tests (rows 15, 21, 22, 33, 34, 39 + secrets, hash mismatch, confidence/file_type, missing artifact, report shape) |
| `docs/research/graphify-feature-matrix.md` | Task-3 rows flipped to `yes` (row 23 annotated), coverage line 34/40, Task-3 verification note incl. row-22 residual closure |

## 3. TDD evidence

1. **Red (before implementation):**
   `.venv/bin/pytest tests/test_importer.py tests/test_projection.py tests/test_fragment_generator.py tests/test_read_model_validator.py -q`
   → exit 2, `Interrupted: 4 errors during collection` —
   `ModuleNotFoundError: No module named 'soul_knowledge.fragment_generator'`
   (and `.graphify_adapter`, `.importer`, `.projection`, `.read_model_validator`).
2. **Green (fresh runs, this tree):**

```
$ .venv/bin/pytest tests/test_importer.py tests/test_projection.py tests/test_fragment_generator.py tests/test_read_model_validator.py -q
.........................................................                [100%]
57 passed in 8.56s
TASK3_EXIT=0

$ .venv/bin/pytest tests/ -q
........................................................................ [ 37%]
........................................................................ [ 75%]
..............................................                           [100%]
190 passed in 15.64s
FULL_EXIT=0            (Task 1: 58 · Task 2: 75 · Task 3: 57)

$ .venv/bin/ruff check src tests           → All checks passed!                (exit 0)
$ .venv/bin/ruff format --check src tests  → 22 files already formatted        (exit 0)
$ .venv/bin/pyright src tests              → 0 errors, 0 warnings, 0 informations (exit 0)
$ uv lock --check                          → Resolved 73 packages in 3ms       (exit 0)
```

The red run also produced the expected intermediate failures while the
implementation landed (missing `RelationKind` import in projection, missing
root→file relation, recovery-key mismatch), each fixed before the green run.

## 4. Defects found and fixed during implementation

- **Missing domain-root→file relation.** `import_file` set `Node.parent_id`
  but never appended the `parent_of` relation event, so
  `store.relations_from("P1")` was empty (the projection would have masked it
  by deriving parent edges from `parent_id`). Caught by
  `test_parent_relation_integrity_and_unresolved_links`; fixed by appending an
  explicit `parent_of` relation per imported file.
- **Crash-recovery probe used mismatched idempotency keys.** The test began a
  journal with a fresh invocation id but appended the domain event under a
  different key, so recovery correctly reported `INTERRUPTED_BEFORE_COMMIT`.
  Test fixed to give the invocation the same key (`idempotency_key="crash-key"`)
  — the store behavior was right, the probe was wrong.
- **`tree_sitter` sys.modules assertion was unsound.** The pinned grammar-set
  test asserted no grammar runtime was loaded, but Graphify's own extractor
  package legitimately loads `tree_sitter` in the locked environment. The
  contract is about the *generator's* surface, so the test now asserts the
  generator module pulls in no `graphify.extractors.*` module.
- **`GRAPHIFY_AMBIGUOUS_SCALE` env override breaks the pinned hub policy.**
  `graphify.cluster.cluster` lets an ambient env var override the
  `ambiguous_scale` argument. The adapter scrubs the variable around the
  partition call so the manifest-recorded policy decides (spec §13.5).
- **Type-safety narrowing in the validator.** Pyright rejected
  `graph.get("nodes") if isinstance(graph.get("nodes"), list)` patterns;
  rewritten to assign-then-narrow. No behavior change.
- **Placeholder left in a monkeypatch line.** An editing artifact
  (`boom if False else crash_on_pointer`) was replaced by the plain symbol
  before any gate ran.

## 5. What the projection actually guarantees

- **Deterministic rebuild.** Replaying the same knowledge events at a fixed
  watermark reproduces byte-identical artifacts and the same content hash —
  across checkout paths and CRLF/LF sources (row 14), and across
  `PYTHONHASHSEED` values for partitioning (row 27, subprocess-verified).
- **Atomic, manifest-gated activation.** Generations are content-addressed;
  every artifact is fsynced and written idempotently (unchanged bytes keep
  inode/mtime); the read-model validator must pass before activation; the
  store CAS (`active_projection_version` + `active_projection_watermark` in
  one transaction) rejects older watermarks; the `CURRENT` pointer swap is
  last and skipped when already correct.
- **Crash discipline.** A torn pointer (generation without manifest), a crash
  between the store CAS and the pointer swap, or a deleted `CURRENT` are all
  detected by `repair_if_stale` and healed by re-derivation; the same method
  is the `AuditLog.recover_incomplete(projection_repair=...)` hook (tested
  end-to-end with a crashed journal).
- **Single writer.** The flock `hold_lock` raises `ProjectorBusy` for a
  competing projector and is released on process death; work committed while
  locked is drained by the next rebuild.
- **Audit-only stability.** Audit events and `knowledge_affecting=False`
  admin events advance `event_seq` only; the projection target, the
  generation hash and `repair_if_stale`'s verdict are unchanged.
- **Known-gap closure.** `system_state.active_projection_version` is now
  populated by activation, so `WriteReceipt.projection_version` and
  `source_knowledge_high_watermark` report the live generation (tested via
  `store.commit` after a rebuild). The generation manifest is the
  authoritative source knowledge high-water mark for readers.

## 6. Concerns

1. **Parallel links vs. simple-graph loads.** `graph.json` preserves distinct
   typed relations on the same node pair (depends_on + supports) while
   declaring `multigraph: false`; a NetworkX load collapses them to one edge.
   This is the explicit simple-graph decision (row 39) and the validator
   asserts the load-view invariants, but Task 4's retrieval must read the
   links list (or tolerate the collapse) rather than assume 1:1 pair→edge.
2. **Row 23 residual stays open.** Per-artifact atomicity + fsync + manifest
   gating is implemented and tested; whole-set durability under real power
   loss and the verified backup/restore side belong to Task 9, so row 23 is
   not counted in the 34/40 verified figure even though its named test passes.
3. **`observe` hashes raw bytes, fragments hash normalized text.** A
   CRLF-only source change produces a new source version (registry) but an
   identical fragment (generator). That is honest provenance, but Task 6's
   relearn diff will see CRLF churn as a content change.
4. **Cohesion values are floats** from NetworkX Louvain; they enter
   `analysis.json` (and therefore the content hash) under the locked pin.
   Cross-platform float stability is asserted only within this locked
   environment (uv.lock), which is the supported surface.
5. **`import_directory` re-parses every file twice** (link-resolution pass).
   All events are idempotent so the store sees no duplicates, but very large
   corpora would want a pending-link table instead. Not measured; ADR-0002's
   perf questions remain open.
6. **Repair cannot shrink.** `repair_if_stale` rebuilds with the shrink guard
   on; a store whose legitimate retire reduced the node count needs an
   explicit `allow_shrink` rebuild by the operator (or Task 6's apply path).
7. **`_hold_lock` is advisory across processes that ignore flock**; the store
   CAS remains the hard guard against out-of-order publication.

## 7. Handoff notes for later tasks

- **Task 4 (retrieval):** load the active generation via
  `GraphifyAdapter.load_graph(generation_dir / "graph.json")` (direction and
  confidence_score restored) and read `projector.active_manifest()` for
  `projection_version` / `source_knowledge_high_watermark`; honor concern 1
  for parallel links; `repair_if_stale()` is the synchronous repair to wire
  into stale-read handling (spec 7.6). Validate any served generation with
  `ReadModelValidator` first.
- **Task 5 (service):** `SeedImporter` uses `append_domain` directly (import
  is a subsystem, not a tool invocation); user-facing mutations must keep
  going through `EventStore.commit` so the journal/audit contract holds.
  `GraphProjector.repair_if_stale` is the `projection_repair` hook for
  `AuditLog.recover_incomplete` at service startup.
- **Task 6 (relearn):** source versions come from
  `SourceRegistry.observe/detect_change` exactly as before; the importer's
  `DEFAULT_PARSER_VERSIONS` defines the compatibility tuple a relearn
  compares against; concern 3 (CRLF) applies to diffs.
- **Task 9 (operations):** owns row 23's residual (whole-set durability /
  power-loss recovery) plus rows 25, 36, 40; the generation directory +
  `CURRENT` + store pointers are the atomic backup unit (spec 13.3).
- **Matrix discipline:** rows 1–22, 24, 26–35, 39 are verified at commit
  `25e62e8`. Any change to the pinned partitioner, hub policy, generator
  version or schema version changes generation content hashes and requires
  the named contract tests to be re-run fresh before any coverage claim.

## Fix round 1

Closes the two Important review findings; minors deferred.

- **F1 — loud parallel-link collapse reporting.** `ValidationReport` gained
  `collapsed_links: tuple[CollapsedLink, ...]` (node pair + sorted relation
  kinds). The simple-graph collapse (matrix row 39) stays and validation still
  passes, but the divergence between `graph.json` and the pinned load view is
  now explicit for Task 4 consumers. Regression probe:
  `tests/test_read_model_validator.py::test_parallel_link_collapse_is_reported_loudly`.
  Recovery doc: `docs/recovery/task-3-F1.md`.
- **F2 — deleted-source retire path.** `SeedImporter.retire_source(scope)`
  emits `node.retire` through `EventStore.commit` with retire-scoped
  idempotency keys for every live node imported from the removed source; new
  `src/soul_knowledge/update_pipeline.py::update_from_changes` is the
  watcher-driven pipeline (retire on `REMOVED`, incremental re-import, rebuild
  with `allow_shrink=True` scoped to the retire batch only). The shrink guard
  still blocks unscoped shrinks. Regression probes: `tests/test_update_pipeline.py`
  (3 tests: retire-and-project, batch-replay idempotency, scoped shrink guard).
  Recovery doc: `docs/recovery/task-3-F2.md`.

TDD evidence: red run before implementation — `tests/test_update_pipeline.py`
collection error (`No module named 'soul_knowledge.update_pipeline'`) and
`test_parallel_link_collapse_is_reported_loudly` failing on the missing
`collapsed_links` attribute (pyright confirmed both).

Fresh gates (this tree):

```
$ .venv/bin/pytest tests/ -q            → 194 passed in 17.37s        (exit 0)
$ .venv/bin/ruff check src tests        → All checks passed!          (exit 0)
$ .venv/bin/ruff format --check src tests → 24 files already formatted (exit 0)
$ .venv/bin/pyright src tests           → 0 errors, 0 warnings        (exit 0)
$ uv lock --check                       → Resolved 73 packages        (exit 0)
```

Concern 1 from section 6 is closed (the collapse is reported); concern 6
(repair cannot shrink) is narrowed: the retire pipeline owns scoped
`allow_shrink` rebuilds, while operator/`repair_if_stale` behavior is
unchanged. No spec, plan, ADR, research or matrix file was modified.
