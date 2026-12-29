-- Schema v8 up (W-A phase 2): artifact-size reduction via deeper schema work.
-- Intern paths/nodes/kinds (TEXT -> INTEGER FK), drop derived columns
-- (symbols.name_tail, files.path_rev), drop the indexes the interning and
-- derived-column diet make redundant, and rebuild the v3 tables with the
-- integer-keyed shape. Mirrors store._SCHEMA_V8_STATEMENTS; parity is pinned
-- by tests.

CREATE TABLE paths (    path_id INTEGER PRIMARY KEY,    path TEXT NOT NULL UNIQUE);

CREATE TABLE nodes (    node_pk INTEGER PRIMARY KEY,    node_id TEXT NOT NULL);

CREATE TABLE kinds (    kind_id INTEGER PRIMARY KEY,    kind TEXT NOT NULL UNIQUE);

INSERT INTO paths (path) SELECT DISTINCT path FROM symbols ORDER BY path;

INSERT INTO nodes (node_id) SELECT DISTINCT node_id FROM symbols ORDER BY node_id;

INSERT INTO nodes (node_id) SELECT DISTINCT source FROM graph_edges WHERE source NOT IN (SELECT node_id FROM nodes) ORDER BY source;

INSERT INTO nodes (node_id) SELECT DISTINCT target FROM graph_edges WHERE target NOT IN (SELECT node_id FROM nodes) ORDER BY target;

INSERT INTO kinds (kind) SELECT DISTINCT kind FROM symbols ORDER BY kind;

INSERT INTO kinds (kind) SELECT DISTINCT kind FROM graph_edges WHERE kind NOT IN (SELECT kind FROM kinds) ORDER BY kind;

INSERT INTO kinds (kind) SELECT DISTINCT kind FROM unresolved_refs WHERE kind NOT IN (SELECT kind FROM kinds) ORDER BY kind;

CREATE TABLE symbols_new (    node_pk INTEGER PRIMARY KEY REFERENCES nodes(node_pk),    name TEXT NOT NULL,    kind_id INTEGER NOT NULL REFERENCES kinds(kind_id),    path_id INTEGER NOT NULL REFERENCES paths(path_id),    line INTEGER NOT NULL,    col INTEGER NOT NULL DEFAULT -1);

INSERT INTO symbols_new (node_pk, name, kind_id, path_id, line, col) SELECT n.node_pk, s.name, k.kind_id, p.path_id, s.line, s.col FROM symbols s JOIN nodes n ON s.node_id = n.node_id JOIN kinds k ON s.kind = k.kind JOIN paths p ON s.path = p.path;

DROP TABLE symbols;

ALTER TABLE symbols_new RENAME TO symbols;

CREATE INDEX idx_symbols_path ON symbols (path_id, line, col);

CREATE TABLE graph_edges_new (    edge_id INTEGER PRIMARY KEY AUTOINCREMENT,    source_pk INTEGER NOT NULL REFERENCES nodes(node_pk),    target_pk INTEGER NOT NULL REFERENCES nodes(node_pk),    kind_id INTEGER NOT NULL REFERENCES kinds(kind_id),    line INTEGER,    col INTEGER,    metadata TEXT,    provenance TEXT);

INSERT INTO graph_edges_new (edge_id, source_pk, target_pk, kind_id, line, col, metadata, provenance) SELECT e.edge_id, ns.node_pk, nt.node_pk, k.kind_id, e.line, e.col, e.metadata, e.provenance FROM graph_edges e JOIN nodes ns ON e.source = ns.node_id JOIN nodes nt ON e.target = nt.node_id JOIN kinds k ON e.kind = k.kind;

DROP TABLE graph_edges;

ALTER TABLE graph_edges_new RENAME TO graph_edges;

CREATE INDEX idx_graph_edges_source_kind ON graph_edges (source_pk, kind_id);

CREATE INDEX idx_graph_edges_target_kind ON graph_edges (target_pk, kind_id);

CREATE TABLE unresolved_refs_new (    ref_id INTEGER PRIMARY KEY AUTOINCREMENT,    source_node_pk INTEGER NOT NULL REFERENCES nodes(node_pk),    target_name TEXT NOT NULL,    name_tail TEXT NOT NULL DEFAULT '',    kind_id INTEGER NOT NULL REFERENCES kinds(kind_id),    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'resolved', 'failed')),    first_seen TEXT NOT NULL,    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),    failure_reason TEXT);

INSERT INTO unresolved_refs_new (ref_id, source_node_pk, target_name, name_tail, kind_id, status, first_seen, attempts, failure_reason) SELECT r.ref_id, n.node_pk, r.target_name, r.name_tail, k.kind_id, r.status, r.first_seen, r.attempts, r.failure_reason FROM unresolved_refs r JOIN nodes n ON r.source_node_id = n.node_id JOIN kinds k ON r.kind = k.kind;

DROP TABLE unresolved_refs;

ALTER TABLE unresolved_refs_new RENAME TO unresolved_refs;

CREATE INDEX idx_unresolved_source ON unresolved_refs (source_node_pk);

CREATE INDEX idx_unresolved_target_name ON unresolved_refs (target_name);

CREATE INDEX idx_unresolved_pending ON unresolved_refs (first_seen, ref_id) WHERE status = 'pending';

CREATE TABLE files_new (    path TEXT PRIMARY KEY,    sha256 TEXT NOT NULL,    size INTEGER NOT NULL CHECK (size >= 0),    mtime INTEGER NOT NULL,    language TEXT NOT NULL DEFAULT 'unknown',    generated_hint INTEGER NOT NULL DEFAULT 0 CHECK (generated_hint IN (0, 1)),    extraction_version INTEGER NOT NULL);

INSERT INTO files_new (path, sha256, size, mtime, language, generated_hint, extraction_version) SELECT path, sha256, size, mtime, language, generated_hint, extraction_version FROM files;

DROP TABLE files;

ALTER TABLE files_new RENAME TO files;

DROP INDEX IF EXISTS idx_symbols_kind;

DROP INDEX IF EXISTS idx_symbols_lower_name;

DROP INDEX IF EXISTS idx_symbols_name_tail;

DROP INDEX IF EXISTS idx_files_language;

DROP INDEX IF EXISTS idx_files_mtime;

DROP INDEX IF EXISTS idx_files_generated;

DROP INDEX IF EXISTS idx_files_path_rev;

-- Recreate the symbols_watch triggers on the new symbols table (the old
-- triggers were dropped together with the old symbols table).
CREATE TRIGGER symbols_watch_ins AFTER INSERT ON symbols BEGIN UPDATE symbols_watch SET seq = seq + 1 WHERE id = 1; END;

CREATE TRIGGER symbols_watch_upd AFTER UPDATE ON symbols BEGIN UPDATE symbols_watch SET seq = seq + 1 WHERE id = 1; END;

CREATE TRIGGER symbols_watch_del AFTER DELETE ON symbols BEGIN UPDATE symbols_watch SET seq = seq + 1 WHERE id = 1; END;
