-- Schema v8 down: reverse the W-A phase 2 interning (rollback to v7).
-- Rebuilds the v3 tables in their v7 TEXT shape (de-interning through the
-- paths/nodes/kinds lookup tables), restores the derived columns
-- (symbols.name_tail, files.path_rev) and the v6/v7 indexes the v8 diet
-- dropped, then drops the interning tables. No user data is lost: the
-- interning is a lossless encoding, and every restored column/index is
-- derived or structural. The v7 index diet is NOT undone here — restoring
-- idx_graph_edges_identity / idx_symbols_name / idx_unresolved_failed_tail
-- is v7's own down step.

-- symbols: de-intern path/kind, restore the node_id TEXT primary key.
CREATE TABLE symbols_old (
    node_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    path TEXT NOT NULL,
    line INTEGER NOT NULL,
    col INTEGER NOT NULL DEFAULT -1
);

INSERT INTO symbols_old (node_id, name, kind, path, line, col)
SELECT n.node_id, s.name, k.kind, p.path, s.line, s.col
FROM symbols s
JOIN nodes n ON s.node_pk = n.node_pk
JOIN kinds k ON s.kind_id = k.kind_id
JOIN paths p ON s.path_id = p.path_id;

DROP TABLE symbols;

ALTER TABLE symbols_old RENAME TO symbols;

-- graph_edges: de-intern source/target/kind back to TEXT columns.
CREATE TABLE graph_edges_old (
    edge_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    target TEXT NOT NULL,
    kind TEXT NOT NULL,
    line INTEGER,
    col INTEGER,
    metadata TEXT,
    provenance TEXT
);

INSERT INTO graph_edges_old (edge_id, source, target, kind, line, col, metadata, provenance)
SELECT e.edge_id, ns.node_id, nt.node_id, k.kind, e.line, e.col, e.metadata, e.provenance
FROM graph_edges e
JOIN nodes ns ON e.source_pk = ns.node_pk
JOIN nodes nt ON e.target_pk = nt.node_pk
JOIN kinds k ON e.kind_id = k.kind_id;

DROP TABLE graph_edges;

ALTER TABLE graph_edges_old RENAME TO graph_edges;

CREATE INDEX idx_graph_edges_source_kind ON graph_edges (source, kind);

CREATE INDEX idx_graph_edges_target_kind ON graph_edges (target, kind);

-- unresolved_refs: de-intern source_node_id/kind back to TEXT columns.
CREATE TABLE unresolved_refs_old (
    ref_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_node_id TEXT NOT NULL,
    target_name TEXT NOT NULL,
    name_tail TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'resolved', 'failed')),
    first_seen TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    failure_reason TEXT
);

INSERT INTO unresolved_refs_old (ref_id, source_node_id, target_name, name_tail, kind, status, first_seen, attempts, failure_reason)
SELECT r.ref_id, n.node_id, r.target_name, r.name_tail, k.kind, r.status, r.first_seen, r.attempts, r.failure_reason
FROM unresolved_refs r
JOIN nodes n ON r.source_node_pk = n.node_pk
JOIN kinds k ON r.kind_id = k.kind_id;

DROP TABLE unresolved_refs;

ALTER TABLE unresolved_refs_old RENAME TO unresolved_refs;

CREATE INDEX idx_unresolved_source ON unresolved_refs (source_node_id);

-- Restore the v6 derived columns and their backfills (byte-equivalent to
-- store._SCHEMA_V6_NAME_TAIL_EXPR / _SCHEMA_V6_PATH_REV_SQL).
ALTER TABLE symbols ADD COLUMN name_tail TEXT NOT NULL DEFAULT '';

UPDATE symbols SET name_tail = substr(replace(replace(substr(name, length(rtrim(name, replace(name, '.', ''))) + 1), '::', char(31)), char(31) || ':', char(31)), length(rtrim(replace(replace(substr(name, length(rtrim(name, replace(name, '.', ''))) + 1), '::', char(31)), char(31) || ':', char(31)), replace(replace(replace(substr(name, length(rtrim(name, replace(name, '.', ''))) + 1), '::', char(31)), char(31) || ':', char(31)), char(31), ''))) + 1);

ALTER TABLE files ADD COLUMN path_rev TEXT NOT NULL DEFAULT '';

UPDATE files SET path_rev = (WITH RECURSIVE _rev (p, acc, i) AS (SELECT files.path, '', length(files.path) UNION ALL SELECT p, acc || substr(p, i, 1), i - 1 FROM _rev WHERE i > 0) SELECT acc FROM _rev WHERE i = 0);

-- Restore the v6/v7 indexes the v8 diet dropped (the v7-dieted three stay
-- dropped — that is v7's down step, not v8's).
CREATE INDEX idx_symbols_path ON symbols (path, line, col);

CREATE INDEX idx_symbols_kind ON symbols (kind);

CREATE INDEX idx_symbols_lower_name ON symbols (lower(name));

CREATE INDEX idx_symbols_name_tail ON symbols (name_tail);

CREATE INDEX idx_unresolved_target_name ON unresolved_refs (target_name);

CREATE INDEX idx_unresolved_pending ON unresolved_refs (first_seen, ref_id) WHERE status = 'pending';

CREATE INDEX idx_files_language ON files (language);

CREATE INDEX idx_files_mtime ON files (mtime);

CREATE INDEX idx_files_generated ON files (path) WHERE generated_hint = 1;

CREATE INDEX idx_files_path_rev ON files (lower(path_rev));

-- Restore the symbols_watch triggers: v8's DROP TABLE symbols destroyed
-- them, and a v7 store has them. Recreated AFTER the name_tail backfill so
-- the backfill does not fire one counter bump per row (v6's own ordering
-- discipline). Restoring them also keeps v6's down step (bare DROP TRIGGER)
-- working when the rollback continues past v7.
CREATE TRIGGER symbols_watch_ins AFTER INSERT ON symbols BEGIN UPDATE symbols_watch SET seq = seq + 1 WHERE id = 1; END;

CREATE TRIGGER symbols_watch_upd AFTER UPDATE ON symbols BEGIN UPDATE symbols_watch SET seq = seq + 1 WHERE id = 1; END;

CREATE TRIGGER symbols_watch_del AFTER DELETE ON symbols BEGIN UPDATE symbols_watch SET seq = seq + 1 WHERE id = 1; END;

-- The interning tables are fully de-referenced now; drop them.
DROP TABLE paths;

DROP TABLE nodes;

DROP TABLE kinds;
