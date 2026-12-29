-- Schema v7 up (W-A index diet): drop three indexes whose measured byte cost
-- on the admitted L1 corpus (scratch/w-a/report.md) exceeds their query value.
-- Behaviour is preserved in the query/write paths, not the storage:
-- * idx_graph_edges_identity (335,872 B on L1) — edge-identity dedup moves to
--   an explicit INSERT ... SELECT ... WHERE NOT EXISTS probe in the write path
--   (served by idx_graph_edges_source_kind / idx_graph_edges_target_kind).
-- * idx_symbols_name (65,536 B) — exact-name lookups are rewritten
--   lower(name) = lower(?) AND name = ? so they seek idx_symbols_lower_name
--   and filter case variants; one name index instead of two overlapping ones.
-- * idx_unresolved_failed_tail (20,480 B) — the failed-ref tail retry is a
--   once-per-pass sweep over a small table; a plain scan suffices.
-- Mirrors store._SCHEMA_V7_STATEMENTS; parity is pinned by tests.

DROP INDEX idx_graph_edges_identity;

DROP INDEX idx_symbols_name;

DROP INDEX idx_unresolved_failed_tail;
