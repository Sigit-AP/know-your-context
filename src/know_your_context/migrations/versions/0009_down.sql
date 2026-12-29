-- Schema v9 down: reverse the unresolved_refs diet (rollback to v8).
--
-- The interning is undone by joining ``first_seen`` back: every row gets the
-- identical ``first_seen`` string it carried at v8, and the table is dropped
-- only after nothing references it (the migration refuses to lose a marker).
--
-- ``name_tail`` is reconstructed from ``(kind, target_name)`` with the same
-- expression the v9 read path uses (``store.UNRESOLVED_NAME_TAIL_SQL``): the
-- code rule for identifier refs, the basename for ``references`` refs. That is
-- exact for every row the two extraction producers write — all 1,121 rows of
-- the admitted L1 corpus and every row the round-trip test builds. It is NOT
-- exact for the one row shape neither producer writes: a ref resurrected by
-- ``pipeline._cascade_file`` for a *path* target whose edge kind is not
-- ``references``, whose old tail was the dot segment of the path. The restored
-- value is the basename there, which no lookup matches either way (retry tails
-- are symbol names).

CREATE TABLE unresolved_refs_old (
    ref_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_node_pk INTEGER NOT NULL REFERENCES nodes(node_pk),
    target_name TEXT NOT NULL,
    name_tail TEXT NOT NULL DEFAULT '',
    kind_id INTEGER NOT NULL REFERENCES kinds(kind_id),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'resolved', 'failed')),
    first_seen TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    failure_reason TEXT
);

INSERT INTO unresolved_refs_old (ref_id, source_node_pk, target_name, name_tail, kind_id, status, first_seen, attempts, failure_reason)
SELECT r.ref_id, r.source_node_pk, r.target_name,
    CASE WHEN k.kind = 'references' THEN substr(r.target_name, length(rtrim(r.target_name, replace(r.target_name, '/', ''))) + 1) ELSE substr(replace(replace(substr(r.target_name, length(rtrim(r.target_name, replace(r.target_name, '.', ''))) + 1), '::', char(31)), char(31) || ':', char(31)), length(rtrim(replace(replace(substr(r.target_name, length(rtrim(r.target_name, replace(r.target_name, '.', ''))) + 1), '::', char(31)), char(31) || ':', char(31)), replace(replace(replace(substr(r.target_name, length(rtrim(r.target_name, replace(r.target_name, '.', ''))) + 1), '::', char(31)), char(31) || ':', char(31)), char(31), ''))) + 1) END,
    r.kind_id, r.status, fs.seen, r.attempts, r.failure_reason
FROM unresolved_refs r
JOIN kinds k ON r.kind_id = k.kind_id
JOIN first_seen fs ON fs.first_seen_id = r.first_seen_id
ORDER BY r.ref_id;

DROP TABLE unresolved_refs;

ALTER TABLE unresolved_refs_old RENAME TO unresolved_refs;

CREATE INDEX idx_unresolved_source ON unresolved_refs (source_node_pk);

CREATE INDEX idx_unresolved_target_name ON unresolved_refs (target_name);

CREATE INDEX idx_unresolved_pending ON unresolved_refs (first_seen, ref_id) WHERE status = 'pending';

-- Nothing references the interning table any more.
DROP TABLE first_seen;