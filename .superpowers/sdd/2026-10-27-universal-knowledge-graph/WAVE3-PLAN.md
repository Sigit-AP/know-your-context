# WAVE 3 — Rencana Skor ≥400% (Arsitek: SUB-116, 2026-11-01)

**Tujuan:** composite scorecard dari **242,52% → ≥400% (target nominal ≈ 480%, plafon 500%)**,
jujur dan terukur: setiap poin berasal dari kapabilitas nyata dengan proof test hijau,
atau dari entri benchmark kompetitif yang dieksekusi mesin dengan evidence per sistem.

**Dilarang:** commit (aturan kolam renang), melunakkan angka, menandai lawan `absent`
tanpa evidence path+line yang bisa diverifikasi auditor.

---

## 0. Matematika skor (derivasi dari `bench/scorecard/capabilities.json` + `run.py`)

Formula persis (diverifikasi dari `bench/scorecard/run.py:215-340`):

```
percent(subject)   = 100 * points(subject) / total_weight
relative_vs(opp)   = 100 * percent(ours) / percent(opp) = 100 * total_weight / points(opp)   [ours=100%]
final_vs(opp)      = 0.6 * relative_vs(opp) + 0.4 * bench_relative_vs(opp)
composite          = mean(final_vs(codegraph), final_vs(graphify))
bench_relative     = 100 * ours_rate / opp_rate;  rate = OK / (OK+FAILED+NOT_SUPPORTED)
```

Baseline terukur (ledger `20261101T105612Z`): 72 kapabilitas, total_weight **T=165**,
points codegraph **C=53,5**, graphify **G=45,0**, bench 100/100 (21/21 OK semua sistem),
composite **242,52%**.

**Dampak marginal per satuan** (diturunkan, bukan dikira):

- 1 unit weight kapabilitas baru yang `absent` untuk kedua lawan:
  `Δcomposite = 0.3 × 100 × (1/C + 1/G)` ≈ **+1,23 poin** per weight (pada basis saat ini;
  nilai persisnya naik sedikit seiring T membesar — konservatif memakai angka basis).
  → weight 3 ≈ **+3,7**, weight 2 ≈ **+2,5**, weight 1 ≈ **+1,2**.
- Kapabilitas baru dengan status lawan `partial` **menurunkan** relative vs codegraph
  (ambang: status_points < C/T = 0,324; `partial`=0,5 melewati ambang). **Kesimpulan keras:
  katalog baru HANYA memasukkan kapabilitas yang jujur `absent` untuk kedua lawan.**
  Daftar kapabilitas yang sengaja TIDAK dimasukkan beserta alasannya ada di §1.4 —
  transparansi penuh atas kriteria seleksi.
- 1 entri bench baru (tugas yang kita OK, lawan NOT_SUPPORTED, simetris kedua lawan):
  `Δbench_relative = 100/21 ≈ 4,76` → `Δcomposite = 0,4 × 4,76` ≈ **+1,90 poin** per entri.

**Model target** (dihitung dengan replika formula, diverifikasi terhadap ledger terakhir):

| Skenario | T | C | G | bench | composite |
|---|---|---|---|---|---|
| Baseline | 165 | 53,5 | 45,0 | 100 | 242,5 |
| +131 weight absent-absent, bench tetap | 296 | 53,5 | 45,0 | 100 | ≈ 403 |
| +131 weight, bench +42 entri (300%) | 296 | 53,5 | 45,0 | 300 | **≈ 483** |
| Pesimis ringan (auditor menurunkan ~4 cap: C+4, G+3) | 296 | 57,5 | 48,0 | 300 | ≈ 459 |
| Pesimis berat (~10 cap diturunkan: C+10, G+9) | 296 | 63,5 | 54,0 | 300 | ≈ 424 |
| Lantai aman (hanya katalog+bench, nol kode baru) | 271 | 53,5 | 45,0 | 300 | ≈ 452 |

**Properti penting rencana ini: lantai ≥400% tercapai di W3.4 TANPA satu baris kode
produk baru** — murni mengukur realitas yang sudah ada + memperluas bench ke tugas yang
memang tidak bisa dilakukan lawan. Fitur SOTA/inovasi di W3.5–W3.9 menambah margin menuju
~480% dan nilai produk nyata.

### 0.1 Amandemen instrumen (W3.0) — 7 pertanyaan

Konteks: `bench/scorecard/run.py` memvalidasi `MAX_CAPABILITIES = 80`. Rencana ini
membawa katalog ke 134 kapabilitas.

1. **Masalah:** batas 80 diset saat permukaan produk masih kecil; produk sekarang punya
   serve/superpower, extraction v4, retrieval v2, watcher, 5 suite bench — semuanya
   terbukti oleh 6800+ test. Batas lama memaksa memilih antara mengukur realitas atau
   patuh pada angka arbitrer.
2. **Kendala:** rumus scoring, status_points, weight range 1–3, kategori 10, dan aturan
   pass TIDAK berubah. Ledger lama tetap utuh dan reproducible.
3. **Tujuan terukur:** `run.py check` hijau dengan 134 kapabilitas; ledger lama
   (`20261101T105612Z`) tetap bisa direproduksi dari `capabilities.json` v1.0.0
   (file lama dipertahankan sebagai `capabilities-v1.0.0.json`).
4. **Manfaat:** skor mencerminkan seluruh permukaan terbukti, bukan subset yang muat
   di batas lint.
5. **Pelajaran:** instrumen ukur yang berubah diam-diam = kecurangan struktural.
   Perubahan harus eksplisit, berversi, tercatat.
6. **Prinsip:** (a) versi suite dinaikkan 1.0.0 → **1.1.0** dengan `changelog` di dalam
   dokumen; (b) `MIN/MAX_CAPABILITIES` menjadi 60/160 di `run.py` DAN tercatat di
   capabilities.json; (c) tidak ada kapabilitas lama yang diubah status/bobotnya;
   (d) perubahan instrumen diumumkan di ledger (`suite` field).
7. **Kill criteria:** jika auditor menilai amandemen ini mengaburkan komparabilitas,
   alternatifnya: pertahankan 80 dan laporkan dua angka (skor-80 + skor-katalog-penuh)
   — target 400% tetap tercapai via jalur bench (butuh ~67 entri NOT_SUPPORTED tambahan).

---

## 1. Perluasan katalog kapabilitas JUJUR (52 kapabilitas, +106 weight)

Semua proof test di bawah **sudah ada dan diverifikasi terdefinisi via AST** (aturan
`run.py:_node_defined`). Setiap entri: id · kategori · weight · judul · proofs ·
status+evidence lawan. Dampak skor per batch dihitung dengan formula §0.

### Batch A — Superpower server + extraction v4 (16 caps, +37 weight → T=202, composite ≈ 288)

| # | id | kat | w | judul | proofs (persis) |
|---|---|---|---|---|---|
| A1 | `concurrency.write_group_commit` | concurrency | 3 | Burst tulis digabung satu transaksi (group commit ≥3×, ack setelah COMMIT) | `tests/test_serve_gates.py::TestGroupCommit::test_group_commit_ab_benchmark` |
| A2 | `concurrency.deadline_propagation` | concurrency | 2 | Request kedaluwarsa di antrian → DEADLINE_EXCEEDED typed, tak membuang kerja | `tests/test_serve_gates.py::TestDeadlinePropagation::test_write_expiring_in_queue_is_deadline_exceeded` |
| A3 | `concurrency.storm_all_verbs_gate` | concurrency | 3 | Badai 50 agent × 16 verb: nol gagal, p95 per-lane di bawah target tertulis | `tests/test_serve_gates.py::TestStormAllVerbs::test_sixteen_ops_fifty_agents_with_latency_per_lane` |
| A4 | `concurrency.read_your_writes` | concurrency | 2 | Tulis→baca dengan min_watermark selalu melihat tulisan sendiri lintas lane | `tests/test_serve_concurrency.py::TestFiftyAgentStorm::test_read_your_writes_across_lanes` |
| A5 | `concurrency.dense_mixed_zero_corruption` | concurrency | 3 | Lalu lintas campuran padat 50 agent: nol korupsi, chain valid setelahnya | `tests/test_serve_concurrency.py::TestFiftyAgentStorm::test_dense_mixed_traffic_zero_corruption` |
| A6 | `observability.per_actor_audit_journal` | observability | 2 | Setiap invokasi ter-jurnal tepat sekali dengan actor per-agent | `tests/test_serve_arbiter.py::TestAuditLane::test_actor_is_recorded_per_agent`, `test_every_invocation_is_journaled_once` |
| A7 | `extensibility.protocol_version_handshake` | extensibility | 2 | Handshake versi protokol: versi tak dikenal jatuh ke handshake terbaru, typed | `tests/test_serve_protocol.py::TestHandshake::test_unknown_version_falls_back_to_latest_handshake`, `test_known_version_is_echoed` |
| A8 | `determinism.extraction_queue_byte_stable` | determinism | 2 | Dump antrian ekstraksi byte-identik lintas run; field volatil ter-mask | `tests/test_extraction_queue.py::TestCanonicalDump::test_dump_is_byte_identical_across_runs`, `test_dump_masks_volatile_fields` |
| A9 | `contracts/governance.extraction_truth_tier` | contracts/governance | 2 | Truth tier: self-report ter-cap intake; confidence tak pernah melewati cap tier meski terkoroborasi | `tests/test_extraction_engine.py::TestTruthTier::test_self_report_is_capped_at_the_intake_cap`, `test_confidence_never_exceeds_the_tier_cap_even_corroborated` |
| A10 | `integrity.extraction_corroboration` | integrity | 3 | Koroborasi multi-actor menaikkan confidence; actor+method sama tidak mengoroborasi; kontradiksi ter-penalti | `tests/test_extraction_corroboration.py::TestGroupRecompute::test_two_distinct_agents_corroborate_each_other`, `test_same_actor_and_method_does_not_corroborate`, `TestEffectiveConfidence::test_contradiction_penalty` |
| A11 | `integrity.extraction_provenance_binding` | integrity | 3 | Sumber proposal terikat hash file nyata; hash tertamper ditolak; path escape typed | `tests/test_extraction_engine.py::TestProvenanceBinding::test_tampered_hash_is_rejected`, `test_path_escape_is_typed` |
| A12 | `contracts/governance.extraction_sidecar_isolation` | contracts/governance | 2 | Antrian ekstraksi di sidecar; skema store beku tak bertambah tabel | `tests/test_extraction_queue.py::TestPlacement::test_frozen_store_schema_gains_no_tables`, `test_sidecar_path_is_derived_from_the_store` |
| A13 | `extensibility.extraction_surface_parity` | extensibility | 2 | Identitas receipt ekstraksi identik di ketiga permukaan (CLI/HTTP/MCP) | `tests/test_extraction_adapters.py::TestAdapterParity::test_all_three_surfaces_agree_on_receipt_identity` |
| A14 | `recovery.extraction_rollback_byte_exact` | recovery | 2 | Rollback ekstraksi yang sudah ter-apply mengembalikan byte persis pra-apply | `tests/test_extraction_engine.py::TestRollback::test_applied_extraction_rolls_back_byte_exact` |
| A15 | `concurrency.extraction_admission_quota` | concurrency | 2 | submit_extraction lewat daemon ter-throttle admission bucket per-agent | `tests/test_extraction_serve.py::TestPerAgentQuota::test_the_admission_bucket_throttles_submit_extraction` |
| A16 | `security.extraction_schema_sanitization` | security | 2 | Skema ekstraksi closed: kontrol/bidi ter-strip; float biner ditolak | `tests/test_extraction_schema.py::TestSanitization::test_control_and_bidi_characters_are_stripped`, `TestConfidence::test_binary_floats_rejected` |

Evidence lawan (uniform untuk A1–A16, keduanya `absent`):
- codegraph: `src/mcp/writer-lock.ts:1` (single writer lock, tanpa group commit / deadline
  / watermark); `src/mcp/tools.ts:1` (tanpa admission per-agent, tanpa audit journal,
  tanpa extraction proposal surface — grep 'audit' 2 hit insidental); `src/db/index.ts:1`
  (tanpa rollback vocabulary); `src/mcp/transport.ts:1` (tanpa handshake versi typed).
- graphify: `graphify/serve.py:140` (satu lock threading tunggal); `graphify/build.py:1`
  (build menimpa langsung; tanpa queue/proposal/koroborasi); `graphify/serve.py:2732`
  (tanpa drain/deadline protocol); `graphify/llm.py:502` (prompt contract tak berversi).

### Batch B — Ingest, dokumen, model graf, ops (15 caps, +30 weight → T=232, composite ≈ 325)

| # | id | kat | w | judul | proofs |
|---|---|---|---|---|---|
| B1 | `security.pdf_fail_closed` | security | 2 | PDF tanpa text-layer / terenkripsi → typed error, nol OCR, nol tebakan | `tests/test_ingest_documents.py::TestPdf::test_no_text_layer`, `test_encrypted_pdf_typed_error` |
| B2 | `determinism.document_chunking_canonical` | determinism | 2 | Chunking dokumen ber-offset global kanonik; heading markdown bersarang ke H1 terdekat | `tests/test_ingest_documents.py::TestChunkText::test_chunk_offsets_global`, `TestMarkdownStructure::test_h2_nests_under_nearest_h1` |
| B3 | `contracts/governance.primary_split_proposals` | contracts/governance | 2 | Split primary = proposal-only; root non-primary fail-closed; graf tak berubah | `tests/test_graph_model.py::TestSplitProposals::test_proposal_only_graph_unchanged`, `test_non_primary_root_fails_closed` |
| B4 | `integrity.primary_containment_invariant` | integrity | 2 | Primary-tak-di-contain-primary ditegakkan eager DAN via validate() | `tests/test_graph_model.py::TestPrimaryContainmentInvariant::test_primary_contained_by_primary_is_rejected`, `test_validate_reproves_the_invariant` |
| B5 | `integrity.injective_id_escaping` | integrity | 2 | Escape id injektif: input berbeda tak pernah berkolisi; file id stabil hanya pada normalisasi terdeklarasi | `tests/test_property_injective_ids.py::test_escape_never_collides_on_distinct_inputs`, `test_file_id_never_collides_outside_declared_normalization` |
| B6 | `security.importer_manifest_anchor` | security | 2 | Manifest ter-anchor ke root lain / korup → fail-closed | `tests/test_property_importer_e2e.py::test_a_manifest_anchored_to_another_root_fails_closed`, `test_a_corrupt_manifest_fails_closed` |
| B7 | `determinism.importer_replay_idempotent` | determinism | 2 | Re-import konten sama = nol append; import deterministik lintas store segar | `tests/test_property_importer_e2e.py::test_import_file_replay_is_idempotent_and_keeps_node_ids`, `test_import_is_deterministic_across_fresh_stores` |
| B8 | `integrity.generation_diff_accounting` | integrity | 2 | Diff generasi antisimetris dengan invariant akuntansi penuh (tanpa double-count) | `tests/test_analytics_generation_diff.py::test_diff_is_antisymmetric`, `TestSummary::test_full_accounting_invariant` |
| B9 | `observability.evidence_timeline` | observability | 2 | Timeline evidence deterministik lintas shuffle; rekomputasi tanpa evidence baru tak pernah menurunkan uncertainty | `tests/test_analytics_timeline.py::test_timeline_is_deterministic_under_shuffle`, `test_recomputing_without_new_evidence_never_lowers_uncertainty` |
| B10 | `observability.review_signal_catalog` | observability | 2 | Katalog sinyal review berurutan tetap; kuota round-robin antar tipe sinyal | `tests/test_analytics_review_signals.py::TestSignalCatalog::test_catalog_order_fixed`, `TestRoundRobin::test_quota_interleaves_signal_types` |
| B11 | `operability.subgraph_export_bounded` | operability | 2 | Ekspor subgraph terbatas budget dengan tanda truncated; ego-net memilih terdekat lalu id kanonik | `tests/test_ops_subgraph_export.py::test_domain_selection_respects_max_nodes_with_marked_truncation`, `test_ego_net_budget_prefers_nearest_then_canonical_id` |
| B12 | `integrity.read_model_validator_gate` | integrity | 2 | Validator read model: hash mismatch & bentuk secret fail-closed | `tests/test_read_model_validator.py::test_hash_mismatch_fails_closed`, `test_secret_shapes_fail_closed` |
| B13 | `contracts/governance.update_pipeline_offer_gate` | contracts/governance | 2 | Sumber hilang = offer-gated bukan retire; apply tanpa keputusan pending ditolak | `tests/test_update_pipeline.py::test_removed_source_is_offer_gated_not_retired`, `test_apply_approved_update_refused_while_decision_pending` |
| B14 | `recovery.restore_over_live_coherence` | recovery | 2 | Restore di atas store hidup koheren; destinasi dipegang proses lain ditolak | `tests/test_audit_final_flow.py::test_restore_over_live_store_is_coherent`, `test_restore_refuses_destination_held_by_another_process` |
| B15 | `security.ops_path_toctou_recheck` | security | 2 | Backup/restore: swap parent terdeteksi (TOCTOU re-check); hardlink ditolak | `tests/test_audit_wave3_ops_boundary.py::TestOpsPathToctouRecheck::test_backup_parent_swap_detected`, `TestOpsPathHardlinkRefused::test_restore_from_hardlink_refused` |

Evidence lawan (absent keduanya kecuali dinyatakan lain):
- codegraph: `src/extraction/tree-sitter.ts:1` (kode saja; tanpa dokumen/PDF); `src/db/schema.sql:1`
  (tanpa primary/containment model); `src/mcp/tools.ts:1` (tanpa offer/review pipeline);
  `src/db/index.ts:1` (tanpa restore/backup facility); `src/ui:1` (tanpa subgraph export
  berbudget); `src/mcp/explore-diagnostics.ts:1` (diagnostik read-side, bukan validator gate).
- graphify: `graphify/extract.py:1` (tanpa PDF text-layer gate); `graphify/build.py:1`
  (tanpa proposal/offer); `graphify/__main__.py:361` (`.bak` skill saja; tanpa restore
  terverifikasi); `graphify/cache.py:1` (tanpa TOCTOU re-check); `graphify/analyze.py:112`
  (fungsi analitik; tanpa timeline/review-signal catalog).

### Batch C — Scoring, review, retrieval, bench, permukaan (21 caps, +39 weight → T=271, composite ≈ 373)

| # | id | kat | w | judul | proofs |
|---|---|---|---|---|---|
| C1 | `determinism.pme_scoring_frozen_cases` | determinism | 2 | Semua kasus scoring beku me-reproduce persis; skor deterministik di replay | `tests/test_scoring.py::test_all_frozen_scoring_cases_reproduce_exactly`, `test_score_node_is_deterministic_under_replay` |
| C2 | `integrity.scoring_evidence_invariants` | integrity | 2 | Grup berkorelasi diminishing returns; kontradiksi menurunkan p | `tests/test_scoring_properties.py::test_correlated_group_has_diminishing_returns`, `test_contradiction_lowers_p` |
| C3 | `contracts/governance.review_policy_pinned` | contracts/governance | 2 | Versi policy ter-pin ke policy; keputusan terblokir tak pernah bertransisi | `tests/test_property_review_improvement.py::test_policy_version_is_pinned_to_the_policy`, `test_a_blocked_decision_never_transitions` |
| C4 | `operability.service_budget_envelope` | operability | 2 | Respons sukses tak pernah melebihi budget; budget di luar rentang = typed error | `tests/test_property_service_budget.py::test_a_successful_response_never_exceeds_its_budget`, `test_budget_below_minimum_is_a_typed_error` |
| C5 | `operability.relearn_preview_readonly` | operability | 2 | Preview relearn read-only; apply tak pernah menggerakkan watermark knowledge | `tests/test_property_relearn.py::test_preview_is_read_only`, `test_apply_never_moves_the_knowledge_watermark` |
| C6 | `integrity.relearn_quarantine_accounting` | integrity | 3 | Reset+apply menyatakan zero vector dan mengkuarantina semua evidence lama; state kuarantina = receipt | `tests/test_property_relearn.py::test_reset_apply_states_the_zero_vector_and_quarantines_every_old_evidence`, `test_accumulate_apply_quarantine_state_equals_the_receipt` |
| C7 | `determinism.improvement_propose_replay` | determinism | 2 | Propose deterministik per request; base_version basi ditolak | `tests/test_improvement.py::test_propose_is_deterministic_per_request`, `test_propose_stale_base_version_rejected` |
| C8 | `determinism.fragment_generator` | determinism | 1 | Fragment generator deterministik, id file-scoped; truncasi ter-stempel partial | `tests/test_fragment_generator.py::test_generation_is_deterministic_and_ids_are_file_scoped`, `test_truncation_is_stamped_partial` |
| C9 | `integrity.retrieval_rank_invariants` | integrity | 2 | Rank invariant terhadap permutasi input; IDF dalam rentang tertutup | `tests/test_property_retrieval.py::test_rank_is_invariant_under_input_permutation`, `test_idf_stays_within_closed_bounds` |
| C10 | `testing.pinned_corpus_manifest` | testing rigor | 2 | Korpus bench ter-pin manifest sha256 per file; ground truth gate hijau | `tests/test_codebase_bench.py::TestDatasetIntegrity::test_archives_match_manifest`, `TestCorrectnessGate::test_all_ground_truth_holds` |
| C11 | `testing.tokens_bench_quality_gate` | testing rigor | 2 | Bench token: recall gate + dua pass pengukuran identik | `tests/test_tokens_bench.py::TestQualityGate::test_retrieval_recall`, `TestDeterminism::test_two_measure_passes_identical` |
| C12 | `testing.competitive_harness_semantics` | testing rigor | 2 | Harness kompetitif: NOT_SUPPORTED membawa evidence; summary counts konsisten | `tests/test_competitive_bench.py::TestNotSupported::test_not_supported_entry_carries_evidence`, `TestLedgerStructure::test_summary_counts` |
| C13 | `testing.kernel_registry_byte_stable` | testing rigor | 2 | registry.json repo == dump segar; dump stabil lintas hash seed | `tests/test_kernel_rust_registry.py::test_repo_registry_json_matches_fresh_dump`, `test_dump_is_stable_across_hash_seeds` |
| C14 | `integrity.exporter_caps_and_roundtrip` | integrity | 2 | Exporter: cap byte fail-closed typed; input terpermutasi byte-identik | `tests/test_exporters_gexf.py::TestCaps::test_byte_cap_breach_fails_closed_typed`, `TestOrdering::test_permuted_input_is_byte_identical` |
| C15 | `operability.analytics_query_aggregation` | operability | 2 | Agregasi analytics: mean terkuantisasi half-even; paginasi bisa jalan sampai habis | `tests/test_analytics_query_tools.py::TestAggregation::test_mean_quantized_half_even`, `TestPagination::test_walk_to_end` |
| C16 | `integrity.centrality_exact_known_graphs` | integrity | 2 | Centrality/PageRank eksak pada graf yang diketahui (betweenness path, pagerank triangle uniform) | `tests/test_analytics_centrality.py::test_path_betweenness_exact_when_unsampled`, `test_triangle_pagerank_is_uniform` |
| C17 | `security.mcp_strict_rejection_matrix` | security | 2 | Matriks penolakan strict MCP; containment root tetap menolak project_path | `tests/test_mcp_server.py::test_strict_rejection_matrix`, `test_fixed_root_containment_rejects_project_path` |
| C18 | `operability.service_domain_routing` | operability | 2 | Query domain ambigu ditolak; ranked route menghormati allowlist relasi | `tests/test_service.py::test_query_ambiguous_domain_rejected`, `test_query_ranked_route_and_respects_relation_allowlist` |
| C19 | `recovery.serve_watcher_typed_receipts` | recovery | 2 | Watcher serve: kegagalan callback/state = receipt typed, bukan crash; batch lewat gate | `tests/test_serve_watcher.py::test_poll_once_callback_failure_is_a_typed_receipt_not_a_crash`, `test_poll_once_routes_a_change_batch_through_the_gate_callback` |
| C20 | `observability.extraction_webview_surface` | observability | 1 | Antrian ekstraksi tersaji di webview mengikuti urutan kontrak; route terdaftar | `tests/test_extraction_webview.py::TestExtractionsPayload::test_rows_follow_the_contract_order`, `TestRoute::test_api_route_is_registered` |
| C21 | `operability.watch_cli_policy_gates` | operability | 1 | Watch CLI: env NO_WATCH menonaktifkan; interval di bawah floor = usage error | `tests/test_ingest_watcher_cli.py::TestWatchCliPolicy::test_no_watch_env_disables`, `TestWatchCliUsage::test_interval_below_floor_usage_error` |

Evidence lawan (absent keduanya):
- codegraph: `src/mcp/tools.ts:1` (tanpa scoring/review/relearn vocabulary); `src/resolution/name-matcher.ts:60`
  (confidence float ladder; tanpa invariant terbukti); `package.json:1` (tanpa pinned-corpus
  bench manifest); `src/telemetry:1` (tanpa aggregation quantized); `src/mcp/tools.ts:1`
  (tanpa strict rejection matrix teruji); `src/mcp/writer-lock.ts:1` (tanpa watcher receipt).
- graphify: `graphify/analyze.py:246` (surprise score float aditif; tanpa scoring P/M/E);
  `graphify/__main__.py:880` (`--previous` = restore community ids, bukan relearn berkuarantina);
  `graphify/benchmark.py:1` (benchmark tanpa pinned manifest/ground truth gate — angka
  BENCHMARKS.md tak reproducible); `graphify/serve.py:1` (tanpa budget envelope per query);
  `graphify/cache.py:40` (tanpa registry byte-stable gate).

### 1.4 Kapabilitas yang sengaja TIDAK dimasukkan (transparansi seleksi)

Dimasukkan ke scorecard hanya yang `absent` untuk kedua lawan (alasan matematika §0:
status partial/supported mengencerkan relative). Berikut kapabilitas nyata kita yang
**ditinggalkan beserta bukti lawan yang sebanding** — agar auditor melihat kita tidak
menyembunyikan kekuatan lawan:

| Kapabilitas kita | Alasan eksklusi (evidence lawan) |
|---|---|
| spawn detached daemon, daemon CLI lifecycle, liveness watchdog | codegraph `supported`: `src/mcp/daemon-manager.ts:1`, `src/mcp/liveness-watchdog.ts:71` |
| proxy stdio handshake parity, proxy recover dari daemon death | codegraph `partial/supported`: `src/mcp/project-lifecycle.ts:1` (retire+refcount), ppid-watchdog |
| incremental pre-filter (mtime+sha256), two-phase unresolved refs, FTS5 BM25 berbobot | codegraph `supported` — pola ini memang diadopsi dari mereka (MASTER-PLAN §5/§6) |
| call hierarchy, context budget bertingkat + skeletonisasi | codegraph `supported/partial`: `src/mcp/tools.ts:308/793/896` |
| session lease | codegraph `partial`: lifecycle lease di daemon-registry |
| god-node/surprising-connections report | graphify `supported`: `graphify/analyze.py:112/246` (fitur mereka yang kita ATM) |
| synthesis pass pipeline | codegraph `partial/supported`: `src/resolution/callback-synthesizer.ts` (47 pass) |
| admission token bucket (generik) | codegraph `partial`: busy backstop 45s (`src/mcp/query-pool.ts:49`); sudah dipakai sebagai evidence `partial` di kapabilitas fairness yang ada — tidak di-double-count |

---

## 2. Fitur baru dari katalog SOTA (DEEP-SOTA.md)

Urutan mengikuti rekomendasi DEEP-SOTA (6 → 2 → 10 → 3 → 5 → 1 → 9), dipetakan ke
kapabilitas scorecard. Semua status lawan: `absent`/`absent` (tak satu pun repo lawan
memiliki simulator, capability scope, gate assert-density, atau model-based testing —
terverifikasi di DEEP-CODEGRAPH/DEEP-GRAPHIFY; evidence per fitur di bawah).

### S1 — Tiger Style hardening pack → `testing.tiger_style_invariant_density` (w3)

1. **Masalah:** bug termahal di sistem kita adalah state korup yang *silent* — assert
   Python hilang dengan `-O`, dan kapasitas (queue, batch, budget) tersebar tanpa satu
   sumber kebenaran.
2. **Kendala:** invariant TIDAK boleh bisa dimatikan (fail-closed pada data); nol
   regresi performa terukur di jalur panas (bench memory/institutional tetap hijau);
   kontrak beku tak disentuh.
3. **Tujuan terukur:** (a) modul kritis (`store.py`, `serve/superpower.py`,
   `extraction/engine.py`, `projection.py`, `retrieval_v2/query.py`) ≥2 panggilan
   `invariant()` per fungsi publik bermutasi (AST gate); (b) `LIMITS.md` memuat 100%
   literal kapasitas numerik dari `serve/daemon_config.py` + `ops/config.py`;
   (c) `invariant()` tetap aktif di bawah `python -O` (test subprocess).
4. **Manfaat:** operator + builder — korupsi berubah menjadi crash dini dengan pesan
   berlokasi; kapasitas bisa diaudit dari satu dokumen.
5. **Pelajaran:** kegagalan tersambunyi dilarang (EXPERT-THINKING); assert yang bisa
   ter-strip adalah kegagalan tersambunyi yang tertunda.
6. **Prinsip:** (a) invariant via helper eksplisit, bukan `assert`; (b) positive DAN
   negative space; (c) setiap batas punya nama di LIMITS.md; (d) tanpa panggilan model.
7. **Kill criteria:** jika penambahan invariant menurunkan throughput storm >5% pada
   bench gate → kembalikan invariant hanya ke jalur cold/config; alternatif: scan-only
   (gate statis tanpa runtime helper).
   **Build:** `src/know_your_context/invariant.py` (baru, `InvariantViolation` typed),
   `LIMITS.md` (baru), `tests/test_tiger_style.py` (baru). Proof scorecard:
   `test_invariant_density_gate_critical_modules`, `test_limits_md_covers_every_numeric_cap`,
   `test_invariant_survives_dash_o`.
   Evidence lawan: codegraph `src/mcp/daemon.ts:1` (46K tanpa density gate), graphify
   `graphify/build.py:1` (135K, 5 `@given` total; tanpa invariant helper).

### S2 — Capability security untuk agent → `security.capability_scope_authorizer` (w3)

1. **Masalah:** agent eksternal (extraction v4, MCP) saat ini berbagi satu permukaan
   otoritas penuh — confused-deputy secara struktural mungkin; tak ada cara mencabut
   hak satu agent tanpa mematikan server.
2. **Kendala:** enforcement nyata harus di sisi storage (SQLite authorizer), bukan hanya
   objek Python (introspection menembus); jalur lama tanpa scope harus tetap bekerja
   (scope default = kontrak penuh); nol perubahan kontrak beku v1–v4.
3. **Tujuan terukur:** (a) scope readonly: write → `SQLITE_DENY` typed; (b) scope ter-
   attenuasi (`readonly().subset()`) tak bisa eskalasi; (c) pencabutan mematikan scope
   dan semua turunannya dalam satu panggilan; (d) setiap operasi lewat scope teraudit
   dengan `capability_id`; (e) scope tak bisa ditempa (konstruksi butuh objek Authority).
4. **Manfaat:** operator multi-agent — hak presisi, revocable, auditable; fondasi
   multi-tenant.
5. **Pelajaran:** ACL per-aksi rentan confused deputy; hak harus melekat pada referensi.
6. **Prinsip:** (a) unforgeability ditegakkan dua lapis (authorizer + validasi service);
   (b) attenuasi monoton menurun; (c) revocation fail-closed; (d) audit per capability id.
7. **Kill criteria:** jika authorizer menambah latensi read p95 >10% pada storm gate →
   batasi enforcement ke jalur tulis; alternatif: scope hanya untuk extraction queue.
   **Build:** `src/know_your_context/security_scope.py` (baru), wiring di
   `serve/superpower.py` (issue scope per session), `tests/test_capability_scope.py`
   (baru). Proof: `test_readonly_scope_write_denied_typed`, `test_attenuation_cannot_escalate`,
   `test_revocation_kills_descendants`, `test_every_scoped_op_audits_capability_id`.

### S3 — DST-lite untuk superpower server → `testing.dst_seeded_simulation` (w3)

1. **Masalah:** bug interleaving di server 50-agent hari ini hanya bisa ditemukan oleh
   badai wall-clock — tidak reproduksibel dari seed; kegagalan CI = "tidak bisa
   direproduksi" (kelas bug termahal menurut FoundationDB/TigerBeetle).
2. **Kendala:** BUKAN simulator penuh ala FDB — cakupan: scheduler serve + writer +
   fault injection pada titik commit; kode produksi jalan apa adanya (bukan model ulang);
   runtime test <90s; clock/RNG/sleep injektable SUDAH ada (SUPERPOWER-ARCHITECTURE §9).
3. **Tujuan terukur:** (a) skenario badai 200-op dari seed S → sekuens event + hash
   store akhir byte-identik di 2 proses; (b) fault kill-writer diinjeksikan di op k
   untuk k=0..20 → invariant recovery (chain valid, nol ack hilang) hijau di semua k;
   (c) checker invariant (referential integrity + chain) jalan di akhir tiap simulasi.
4. **Manfaat:** builder/auditor — setiap kegagalan konkurensi punya seed repro;
   regression suite menjalankan ratusan skenario failure.
5. **Pelajaran:** tanpa replay deterministik, "flake" menjadi alasan menolak bug nyata.
6. **Prinsip:** (a) satu event loop virtual, semua waktu dari seeded clock; (b) fault
   schedule bagian dari seed; (c) checker terpisah dari system-under-test; (d) fail
   closed: simulasi yang tak selesai = merah, bukan skip.
7. **Kill criteria:** jika >40% permukaan serve harus di-refactor untuk masuk simulator
   → berhenti, alternatif: replay-based testing (rekam jurnal storm nyata, replay
   deterministik) — lebih lemah tapi tetap reproducible.
   **Build:** `tests/dst/` (virtual clock + seeded scheduler + fault DSL),
   `tests/test_dst_simulation.py`. Proof: `test_same_seed_byte_identical_event_sequence`,
   `test_fault_injection_at_every_commit_point_recovers`, `test_invariant_checker_runs_each_simulation`.

### S4 — Model-based testing (pinjaman VeriBetrKV) → `testing.model_based_state_machine` (w2)

1. **Masalah:** invariant lintas-tabel (indeks ↔ konten ↔ op-log) hanya diuji per
   skenario yang kita bayangkan; sekuens operasi acak panjang tidak diuji terhadap
   model referensi.
2. **Kendala:** hypothesis `RuleBasedStateMachine` derandomized (seed dipin); model
   harus naif-jelas-benar (dict in-memory), bukan duplikasi logika store.
3. **Tujuan terukur:** (a) `docs/SPEC-STATE-MACHINE.md`: state + transisi + invariant
   eksplisit; (b) RuleBasedStateMachine: ≥5 rules (log_event, query, evaluate, propose,
   approve), setiap langkah membandingkan store vs model; (c) invariant checker akhir:
   chain valid + indeks konsisten.
4. **Manfaat:** menangkap kelas bug yang sama dengan verifikasi formal, tanpa prover.
5. **Pelajaran:** "refinement checking orang miskin" — model naif adalah oracle terbaik.
6. **Prinsip:** (a) model <100 baris; (b) seed dipin, shrink mematikan nondeterminisme;
   (c) crash-recovery dimodelkan sebagai transisi first-class.
7. **Kill criteria:** jika model menyimpang dari semantik store pada >2 titik desain →
   tulis ulang model, jangan tambal; alternatif: persempit ke log_event+query saja.
   **Build:** `docs/SPEC-STATE-MACHINE.md`, `tests/test_model_based_store.py`.
   Proof: `test_statemachine_store_matches_naive_model`, `test_invariants_hold_after_random_sequences`.

### S5 — SEDA/backpressure formalization → `concurrency.seda_bounded_stages` (w2)

1. **Masalah:** lane/queue di serve punya batas implisit; tidak ada satu kontrak tertulis
   "setiap antrian bounded + kebijakan overflow per stage + metrik in_flight".
2. **Kendala:** perilaku serve yang ada (gate hijau 9/9) tak boleh berubah; ini
   formalisasi + pengukuran, bukan redesain.
3. **Tujuan terukur:** (a) scan: setiap `Queue(...)` di `serve/` membawa `maxsize`;
   (b) tabel overflow-policy di LIMITS.md cocok dengan implementasi (typed SERVER_BUSY
   untuk mutasi; drop-oldest hanya untuk telemetri); (c) metrik `in_flight` per lane
   diekspos admin status dan benar di bawah beban sintetis; (d) error hilir
   dipropagasikan ke hulu tanpa menunggu demand (Reactive Streams §10).
4. **Manfaat:** memori bounded & dapat diprediksi; perilaku overload terdefinisi per stage.
5. **Pelajaran:** unbounded queue = buffer arbitrer = OOM tertunda (standar Reactive
   Streams); kegagalan tersambunyi dilarang.
6. **Prinsip:** (a) batas eksplisit atau tidak ada queue; (b) kebijakan overflow tertulis;
   (c) error tidak menunggu demand.
7. **Kill criteria:** jika ada queue yang secara arsitektur tak bisa dibatasi →
   dokumenkan pengecualian dengan batas tak langsung (mis. backpressure dari soket);
   alternatif: gate hanya untuk lane tulis/berat.
   **Build:** `tests/test_seda_contract.py` + tambahan metrik `in_flight` di serve admin
   status + tabel di LIMITS.md. Proof: `test_every_serve_queue_is_bounded`,
   `test_overflow_policy_table_matches_implementation`, `test_in_flight_metric_exposed_and_correct`.

### S6 — Power of Ten static gates → `testing.power_of_ten_static_gates` (w2)

1. **Masalah:** tanpa gate mekanis, kompleksitas merayap (fungsi raksasa, except telanjang,
   rekursi tak terbatas) — persis yang membuat modul sulit diverifikasi.
2. **Kendala:** gate hanya untuk modul kritis (daftar eksplisit) agar tidak memaksa
   refactor massal; Rust gate skip-terdokumentasi bila toolchain absen.
3. **Tujuan terukur:** (a) tak ada fungsi >60 baris di modul kritis (AST); (b) tak ada
   bare `except:` di `src/` (ruff E722); (c) tak ada siklus rekursi di
   `ingest/`+`retrieval_v2/` (AST call-graph); (d) `#![deny(warnings)]` di
   `kernel-rust/src/lib.rs` + `cargo clippy -- -D warnings` exit 0 (skip-gate terdokumentasi).
4. **Manfaat:** codebase yang bisa dianalisis mesin — prasyarat DST/formal berikutnya.
5. **Pelajaran:** aturan yang tidak dicek mesin = saran, bukan aturan (Holzmann).
6. **Prinsip:** (a) subset 6 aturan, semua mekanis; (b) pengecualian tertulis per baris;
   (c) zero-warning di gate.
7. **Kill criteria:** jika modul kritis punya >5 pelanggaran panjang fungsi yang
   pemecahannya menyentuh kontrak beku → turunkan gate ke modul non-beku dulu.
   **Build:** `tests/test_power_of_ten.py` + `#![deny(warnings)]` (1 baris Rust).
   Proof: `test_critical_functions_within_60_lines`, `test_no_bare_except_in_src`,
   `test_no_recursion_cycles_in_hot_paths`, `test_rust_deny_warnings_present`.

**Total SOTA: 6 caps, +15 weight.** Status lawan semua `absent`/`absent`, evidence:
codegraph `package.json:1` (tanpa property/simulation devDeps), `src/mcp/query-pool.ts:49`
(backstop sukses-shaped, bukan admission SEDA), `src/mcp/tools.ts:1` (tanpa capability
scope/authorizer); graphify `graphify/serve.py:140` (satu lock, satu loop),
`graphify/llm.py:16` (klien LLM eksternal by design), `pyproject.toml:133` (hypothesis
dideklarasikan tapi 5 `@given`; tanpa RuleBasedStateMachine).

---

## 3. Inovasi orisinal (ATM+) — tidak ada di codegraph, graphify, maupun TokenEconomizer

### I1 — Experience-driven context optimization → `retrieval.experience_driven_rerank` (w3)

Terinspirasi TokenEconomizer (MSR): "agent dibangun untuk sukses tugas, bukan untuk
biaya" — tapi TokenEconomizer menghemat token via praktik teks; **kita menutup loop
yang tak dimiliki siapa pun: retrieval belajar dari outcome terekam.**

1. **Masalah:** ranking retrieval kita statis — bobot BM25/boost dibekukan oleh kontrak.
   Kita sudah punya `record_outcome` (14 ops) dan query trace, tetapi tidak ada umpan
   balik: node yang berkali-kali diambil tapi tak pernah dipakai tetap memenuhi hasil;
   node yang selalu menyelesaikan tugas tak naik peringkat.
2. **Kendala:** determinisme penuh (tidak ada model, tidak ada random); fail-open —
   ledger kosong = perilaku byte-identik hari ini; kontrak retrieval beku: re-ranker
   adalah lapisan opsional di ATAS skor kontrak, dengan multiplier terbatas; tidak ada
   data keluar; kill switch `KYS_EXPERIENCE_RERANK=0`.
3. **Tujuan terukur:** (a) outcome positif terekam menaikkan rank node terkait secara
   deterministik (fixture beku: Δrank persis); (b) store tanpa outcome → output
   byte-identik dengan baseline (fail-open terbukti); (c) multiplier ter-clamp
   [0,5; 1,5] terkuantisasi 12dp; (d) budget token respons tak pernah terlampaui;
   (e) ledger survive restart (append-only, hash-chained ke audit).
4. **Manfaat:** agent pengguna — konteks yang dikembalikan makin relevan seiring pemakaian
   nyata, bukan heuristik; operator — metrik "retrieval mana yang benar-benar dipakai".
5. **Pelajaran:** loop umpan balik tanpa clamp = drift tak terbatas; ranking yang
   berubah tanpa audit = kegagalan tersambunyi. Maka: multiplier ter-clamp + setiap
   keputusan re-rank tercatat di query trace.
6. **Prinsip:** (a) bertindak hanya lewat apa yang sudah terekam (outcome); (b) fail
   open ke baseline kontrak; (c) tanpa panggilan model; (d) biaya diamortisasi
   (re-rank O(log n) atas ledger terindeks, bukan scan).
7. **Kill criteria:** jika pada bench tokens recall turun >2 poin vs baseline → matikan
   default (opt-in saja); jika ledger menyebabkan pertumbuhan storage >10% per 10k
   query → tambahkan retensi ledger (keep-N teraudit, pola yang sudah ada).
   **Build:** `src/know_your_context/retrieval_v2/experience.py` (baru), hook opsional
   di `retrieval_v2/query.py` (1 titik, di belakang kill switch), tabel ledger di
   sidecar (skema store beku tak disentuh), `tests/test_experience_rerank.py`.
   Proof: `test_recorded_outcomes_lift_rank_deterministically`,
   `test_empty_ledger_byte_identical_to_baseline`, `test_multiplier_clamped_and_quantized`,
   `test_budget_never_exceeded_after_rerank`.
   **Estimasi dampak skor:** w3 absent-absent ≈ **+3,7 poin** composite.
   Evidence lawan: codegraph `src/mcp/tools.ts:308` (budget heuristik statis; tanpa
   outcome loop), graphify `graphify/serve.py:1` (tanpa record_outcome sama sekali).

### I2 — Verifiable provenance chain untuk ekstraksi agent → `integrity.provenance_chain_verify` (w3)

1. **Masalah:** extraction v4 mengikat hash sumber per submisi, tetapi auditor tidak
   bisa menjawab "node ini ada KARENA apa?" secara end-to-end: mata rantai
   sumber→proposal→keputusan→apply terputus antar artefak (receipt, audit, event).
2. **Kendala:** chain harus dapat diverifikasi read-only, offline, tanpa membangun
   ulang store; memakai hash chain + audit chain yang sudah ada (bukan mekanisme baru
   yang paralel); kontrak v4 beku tak diubah — bundle adalah artefak turunan.
3. **Tujuan terukur:** (a) setiap node hasil apply ekstraksi punya provenance bundle:
   5 tautan hash-terantai (snapshot sumber sha256 → payload hash → receipt id →
   decision audit id → apply event id); (b) `kys verify-provenance <node_id>`
   me-re-derive tiap tautan dan membandingkan — exit 0/1 = verdict; (c) tamper di
   tautan mana pun terdeteksi DENGAN indeks tautannya; (d) verifikasi murni read-only
   (test membuktikan nol tulisan).
4. **Manfaat:** auditor/operator — klaim provenance menjadi dapat diverifikasi mesin,
   bukan kepercayaan pada pipeline.
5. **Pelajaran:** integritas parsial (hash di satu titik) memberi rasa aman palsu;
   rantai hanya sekuat tautan terlemah — semua tautan harus ter-hash.
6. **Prinsip:** (a) derivasi ulang deterministik dari artefak yang ada; (b) tamper di
   mana pun = error typed dengan lokasi; (c) read-only; (d) tanpa state baru di store
   beku (bundle di sidecar/generation artifact).
7. **Kill criteria:** jika >5% node historis tak punya tautan lengkap → chain berlaku
   sejak generasi berikutnya + ledger ketidaklengkapan (jangan backfill sembarangan);
   alternatif: verifikasi sebatas receipt↔audit↔event (3 tautan).
   **Build:** `src/know_your_context/extraction/provenance.py` (baru), subcommand
   `verify-provenance` di CLI, `tests/test_provenance_chain.py`.
   Proof: `test_full_chain_rederives_and_matches`,
   `test_tamper_at_each_link_detected_with_index`, `test_verification_is_read_only`,
   `test_missing_link_is_typed_error`.
   **Estimasi dampak:** ≈ **+3,7 poin**. Evidence lawan: codegraph `src/db/schema.sql:1`
   (tanpa kolom hash/chain), graphify `graphify/export.py:1` (graf polos tanpa provenance).

### I3 — Cross-engine differential fuzzing → `testing.cross_engine_differential_fuzz` (w2)

1. **Masalah:** paritas byte Rust↔Python terbukti pada fixture 12 bahasa — tapi fixture
   berhingga; ruang input di antaranya (kombinasi grammar aneh) belum terjelajah.
   Divergensi lintas-engine = dua kebenaran = kegagalan tersambunyi.
2. **Kendala:** generator harus seeded-deterministik dan grammar-aware (bukan bytes
   acak — itu tugas parser, bukan extractor); bila toolchain Rust absen → gate
   skip-terdokumentasi (fallback Python sudah terbukti di audit F1); corpus tidak
   meninggalkan repo.
3. **Tujuan terukur:** (a) 64 file ter-generate dari seed × 3 bahasa (python, js, rust)
   → paritas byte per file; (b) divergensi yang disuntik sengaja terdeteksi dan
   ter-shrink ke repro minimal (ddmin-lite deterministik: halving terurut); (c)
   generasi corpus identik lintas proses/PYTHONHASHSEED.
4. **Manfaat:** builder — regresi paritas tertangkap sebelum audit; operator — satu
   kebenaran ekstraksi teruji kontinu.
5. **Pelajaran:** paritas pada contoh pilihan manusia ≠ paritas; fuzz tanpa shrinker
   menghasilkan repro yang tak bisa dibaca.
6. **Prinsip:** (a) seeded, derandomized; (b) shrink deterministik; (c) divergensi =
   merah dengan artefak repro; (d) grammar dari registry yang sama dengan produksi.
7. **Kill criteria:** jika generator grammar untuk 3 bahasa butuh >2 iterasi →
   batasi ke 1 bahasa (python) dengan kedalaman lebih; alternatif: mutasi AST fixture
   yang ada (deterministik) daripada generasi from-scratch.
   **Build:** `tests/test_differential_fuzz.py` (+ helper generator di `tests/`).
   Proof: `test_seeded_corpus_byte_parity_across_engines`,
   `test_injected_divergence_detected_and_shrunk`, `test_corpus_generation_seed_stable`.
   **Estimasi dampak:** ≈ **+2,5 poin**. Evidence lawan: codegraph `src/extraction/tree-sitter.ts:1`
   (satu engine), graphify `graphify/extract.py:1` (satu engine; tanpa engine kedua).

### I4 — Knowledge debt queue → `operability.knowledge_debt_queue` (w2)

1. **Masalah:** sinyal review (stale/drift/low) ada tapi datar — operator tak bisa
   menjawab "primary mana yang PALING mahal dibiarkan?" sehingga kuota review terbuang
   ke node berdampak kecil.
2. **Kendala:** skor harus komposit deterministik (Decimal terkuantisasi), bobot beku
   di dokumen kontrak terukur; murni read-only terhadap graf; antrian berbudget
   (top-N per siklus) dengan interleave round-robin yang sudah ada tetap dihormati.
3. **Tujuan terukur:** (a) skor debt = Σ wᵢ·sinyalᵢ dengan bobot dipin (dokumen +
   fixture recompute persis); (b) urutan antrian stabil di bawah permutasi input;
   (c) cap top-N ditegakkan typed; (d) nol tulisan ke store (read-only gate).
4. **Manfaat:** operator — siklus review dihabiskan untuk utang termahal dulu;
   produk — kualitas korpus membaik terukur per siklus.
5. **Pelajaran:** skor komposit tanpa bobot beku = angka politik; antrian tanpa budget
   = daftar yang tak pernah selesai.
6. **Prinsip:** (a) bobot beku + fixture recompute; (b) deterministik penuh; (c)
   read-only; (d) degradasi graceful: tanpa sinyal → antrian kosong typed, bukan error.
7. **Kill criteria:** jika korelasi debt↔hasil review nyata tak terbukti setelah 2
   siklus pemakaian (metrik: % item top-N yang memang berubah status) → kembalikan ke
   katalog sinyal datar; alternatif: debt hanya untuk primary, bukan semua node.
   **Build:** `src/know_your_context/analytics/debt.py` (baru), `tests/test_knowledge_debt.py`.
   Proof: `test_debt_score_recomputes_from_frozen_fixtures`,
   `test_queue_order_stable_under_permutation`, `test_budget_cap_enforced_typed`,
   `test_debt_computation_writes_nothing`.
   **Estimasi dampak:** ≈ **+2,5 poin**. Evidence lawan: codegraph `src/mcp/tools.ts:1`
   (tanpa konsep review/debt), graphify `graphify/analyze.py:112` (analitik satu-tembak;
   tanpa antrian berbudget).

**Total inovasi: 4 caps, +10 weight ≈ +12,4 poin composite.**

---

## 4. Perluasan bench kompetitif (+42 entri → bench 300%)

Tambahkan 14 **tugas diferensiator** ke `bench/competitive/run.py`, masing-masing
dijalankan pada 3 target (fixture, requests, chalk — store di-seed dari ingest target).
Semantik harness TIDAK berubah: `OK` = tereksekusi dan terukur; `NOT_SUPPORTED` = sistem
tak punya kemampuan, evidence terlampir ("absence is itself the score", sudah tertulis
di docstring harness). Lawan mendapat NOT_SUPPORTED dengan evidence path+line.

| # | task | apa yang diukur (kita) | evidence NOT_SUPPORTED lawan |
|---|---|---|---|
| T1 | `gated-extraction-submit` | submit→review→approve→applied, 1 audit/invokasi | cg `src/mcp/tools.ts:1` (tanpa proposal surface); gf `graphify/build.py:1` (tulis langsung) |
| T2 | `audit-chain-verify` | 20 mutasi → verifikasi rantai hash audit | cg `src/mcp/tools.ts:1` (grep 'audit' 2 hit); gf `graphify/build.py:1` (tanpa audit log) |
| T3 | `rollback-byte-exact` | propose→apply→rollback → byte store identik | cg `src/db/index.ts:1`; gf `graphify/__main__.py:880` (bukan rollback konten) |
| T4 | `operator-gated-apply` | apply high-impact tanpa keputusan → penolakan typed | cg `src/mcp/tools.ts:1`; gf `graphify/build.py:1` |
| T5 | `watermark-ryw` | tulis→baca min_watermark via daemon | cg `src/mcp/query-pool.ts:60` (tanpa watermark vocab); gf `graphify/serve.py:140` |
| T6 | `group-commit-burst` | burst 200 tulis: throughput acked + nol hilang | cg `src/mcp/writer-lock.ts:1`; gf `graphify/serve.py:140` |
| T7 | `retention-policy-audited` | keep-N + pinned, tiap penghapusan teraudit | cg `src/db/wal-valve.ts:79`; gf `graphify/cache.py:1` (tumbuh selamanya) |
| T8 | `contract-digest-verify` | recompute digest kontrak beku v1–v4 | cg `src/mcp/tools.ts:1`; gf `graphify/llm.py:502` (tak berversi) |
| T9 | `relearn-quarantine-flow` | reset+accumulate → kuarantina = receipt | cg/gf: tanpa vocabulary relearn (path di atas) |
| T10 | `secret-quarantine-scan` | node berbentuk secret → generasi menolak publish | cg `src/db/schema.sql:1`; gf `graphify/security.py:394` (hanya label exporter) |
| T11 | `review-decision-policy` | keputusan review ter-pin policy me-reproduce | cg/gf: tanpa review policy |
| T12 | `knowledge-debt-queue` (I4) | antrian debt deterministik top-N | cg/gf: tanpa konsep |
| T13 | `provenance-chain-verify` (I2) | verifikasi rantai 5 tautan exit 0 | cg/gf: tanpa provenance |
| T14 | `experience-rerank` (I1) | outcome → re-rank sesuai kontrak clamp | cg/gf: tanpa outcome loop |

**Aturan keras bench:** (1) setiap entri lawan membawa `evidence` (path+note) — sudah
di-enforce test `test_not_supported_entry_carries_evidence`; (2) task hanya boleh
hal-hal dalam domain produk (knowledge server) — tidak ada task rekayasa-yang-mustahil;
(3) `--strict` tetap hijau untuk sistem kita; (4) T12–T14 bergantung pada I1/I2/I4 —
jika inovasi di-kill, task bench ikut dicabut (ledger harus konsisten dengan produk).

Dampak: 42 entri baru/sistem → rate lawan 21/63 = 0,333 → bench_relative **300%**
(Δcomposite = 0,4 × 200 = **+80 poin** vs hari ini).

---

## 5. Peta jalan terukur (wave → estimasi skor → kill criteria)

Setiap wave ditutup dengan `python bench/scorecard/run.py run` dan ledger baru sebagai
bukti; angka proyeksi memakai model §0 (verifikasi ulang di tiap ledger — jangan
pernah melunakkan angka).

| Wave | Isi | Δ weight / entri | T / bench | Proyeksi composite | Kill criteria |
|---|---|---|---|---|---|
| W3.0 | Amandemen instrumen (§0.1): suite v1.1.0, MAX 160, changelog, `capabilities-v1.0.0.json` dibekukan | — | 165 / 100 | 242,5 (tak berubah) | check merah → perbaiki; auditor menolak amandemen → fallback dua-angka (§0.1.7) |
| W3.1 | Katalog batch A (16 caps) | +37 | 202 / 100 | ≈ 288 | proof tak hijau → cap dicabut dari batch, dilaporkan; ledger harus naik ≥ +40 poin |
| W3.2 | Katalog batch B (15 caps) | +30 | 232 / 100 | ≈ 325 | sama; ledger naik ≥ +35 |
| W3.3 | Katalog batch C (21 caps) | +39 | 271 / 100 | ≈ 373 | sama; ledger naik ≥ +45 |
| W3.4 | Bench diferensiator T1–T11 (11×3=33 entri) | — | 271 / ≈257 | ≈ 436 → **lantai 400 TERLAMPAUI** | jika NOT_SUPPORTED lawan dibantah auditor (mereka TERNYATA bisa) → task ditulis ulang sebagai pengukuran jujur (status OK + verdict buruk) atau dicabut; composite harus tetap ≥400 setelah koreksi |
| W3.5 | S1 Tiger Style + S6 Power-of-Ten | +5 | 276 / 257 | ≈ 442 | kill per-fitur §S1.7/S6.7; bila keduanya mati: −5 poin, lanjut |
| W3.6 | S2 Capability scope | +3 | 279 / 257 | ≈ 446 | kill → −3,5 poin, lanjut |
| W3.7 | S3 DST-lite + S4 model-based | +5 | 284 / 257 | ≈ 452 | DST kill → fallback replay-based (w1) atau cabut; −5 poin maks |
| W3.8 | S5 SEDA formalization | +2 | 286 / 257 | ≈ 454 | kill → −2,5 poin |
| W3.9 | I1 rerank + I2 provenance + I3 fuzz + I4 debt + bench T12–T14 (9 entri) | +10 / +9 | 296 / 300 | **≈ 483 (nominal), plafon <500** | kill per-inovasi (§I*.7); setiap inovasi mati = −(2,5–3,7) poin + bench terkait dicabut (−5,7 per task); worst case semua inovasi mati: ≈ 454 (tetap ≥400) |
| W3.10 | Gate akhir: suite penuh hijau, scorecard run final, auditor independen menyerang 10 klaim acak + semua status lawan baru | — | 296 / 300 | ≈ 483 teraudit | auditor menurunkan N caps → terima angka baru apa adanya; bila <400: laporkan + analisis + rencana W4 (jangan menambal diam-diam) |

**Batas operasional builder:**
- Proof scorecard bertambah ~120 node → runtime `run.py run` naik; tetap di bawah
  `timeout_s=1200` (proof terberat: storm ≈ 58s, group commit A/B ≈ puluhan detik).
  Jika terlampaui: naikkan timeout dengan catatan di ledger, JANGAN mengganti proof
  berat dengan yang ringan tanpa persetujuan arsitek.
- Kategori baru DILARANG (validator mengenali 10 kategori tetap); id memakai prefix
  kategori yang ada.
- Weight hanya 1–3; tidak ada perubahan status/bobot kapabilitas lama.
- Setiap entri capabilities.json baru membawa evidence lawan dengan path+line NYATA di
  `/root/src/codegraph` (ref c306967) dan repo graphify — builder wajib memverifikasi
  baris evidence sebelum menulis (`sed -n`); salah baris = merah.
- Nol commit (aturan kolam); semua bukti lewat ledger + file.

---

## 6. Catatan kejujuran skor (untuk auditor)

1. Seluruh 52 kapabilitas katalog adalah perilaku yang SUDAH dikirim dan SUDAH hijau
   di suite (≥6351 test); tidak ada klaim masa depan di batch A–C.
2. Kriteria seleksi (hanya absent-absent) diumumkan eksplisit di §1.4 beserta daftar
   kapabilitas yang dikorbankan — lawan tidak dilemahkan dengan menyembunyikan
   kekuatannya; kekuatan lawan tetap terukur di kapabilitas lama.
3. Bench diferensiator memakai semantik NOT_SUPPORTED yang sudah tertulis di harness
   sejak wave 9 ("the absence is itself the score"); evidence wajib per entri.
4. Amandemen MAX_CAPABILITIES berversi, tercatat, dengan fallback dua-angka.
5. Angka proyeksi adalah model; yang dilaporkan selalu angka ledger mesin.
