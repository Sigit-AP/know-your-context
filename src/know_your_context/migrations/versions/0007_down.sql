-- Schema v7 down: restore the three dieted indexes (rollback to v6). No user
-- data is lost — indexes are structural and rebuilt from table content. The
-- v7 write/query paths remain correct with the indexes present (the dedup
-- probe and the lower-name-seeking exact lookup do not depend on their
-- absence), so a store rolled back to v6 still opens and behaves identically.

CREATE UNIQUE INDEX idx_graph_edges_identity
    ON graph_edges (source, target, kind, IFNULL(line, -1), IFNULL(col, -1));

CREATE INDEX idx_symbols_name ON symbols (name);

CREATE INDEX idx_unresolved_failed_tail ON unresolved_refs (name_tail) WHERE status = 'failed';
