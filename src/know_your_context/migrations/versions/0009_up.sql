-- Schema v9 up (W-C, the unresolved_refs diet). Two levers, both lossless:
--
-- 1. ``unresolved_refs.first_seen`` TEXT -> ``first_seen_id`` FK into the new
--    ``first_seen(seen)`` table. The column is not a timestamp: the pipeline
--    stamps a deterministic provenance marker (``ingest:<sha256[:16]>``,
--    ``resurrect:<relpath>``). The text is kept verbatim, once per distinct
--    value, and the read path joins it back, so callers see the identical
--    string.
-- 2. ``unresolved_refs.name_tail`` dropped: it is derived from
--    ``(kind, target_name)`` — the code extractor's rule (after the last '.',
--    then the last '::') for identifier refs, the basename for ``references``
--    (markdown link) refs. ``store.UNRESOLVED_NAME_TAIL_SQL`` is the single
--    definition both the read path and the down script use.
--
-- Mirrors ``store._SCHEMA_V9_STATEMENTS``; parity is pinned by tests.

CREATE TABLE first_seen (
    first_seen_id INTEGER PRIMARY KEY,
    seen TEXT NOT NULL UNIQUE
);

INSERT INTO first_seen (seen) SELECT DISTINCT first_seen FROM unresolved_refs ORDER BY first_seen;

CREATE TABLE unresolved_refs_new (
    ref_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_node_pk INTEGER NOT NULL REFERENCES nodes(node_pk),
    target_name TEXT NOT NULL,
    kind_id INTEGER NOT NULL REFERENCES kinds(kind_id),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'resolved', 'failed')),
    first_seen_id INTEGER NOT NULL REFERENCES first_seen(first_seen_id),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    failure_reason TEXT
);

INSERT INTO unresolved_refs_new (ref_id, source_node_pk, target_name, kind_id, status, first_seen_id, attempts, failure_reason)
SELECT r.ref_id, r.source_node_pk, r.target_name, r.kind_id, r.status, fs.first_seen_id, r.attempts, r.failure_reason
FROM unresolved_refs r JOIN first_seen fs ON fs.seen = r.first_seen
ORDER BY r.ref_id;

DROP TABLE unresolved_refs;

ALTER TABLE unresolved_refs_new RENAME TO unresolved_refs;

CREATE INDEX idx_unresolved_source ON unresolved_refs (source_node_pk);

CREATE INDEX idx_unresolved_target_name ON unresolved_refs (target_name);

CREATE INDEX idx_unresolved_pending ON unresolved_refs (first_seen_id, ref_id) WHERE status = 'pending';
