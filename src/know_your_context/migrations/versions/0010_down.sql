-- Schema v10 down: drop the ``nodes.node_id`` index.
--
-- Restores the exact v9 shape (no index on the column). No data is touched.
-- Rolling back is safe but reinstates the full-scan behaviour every intern
-- lookup paid for: 15.5207 ms instead of 0.0172 ms per probe on a 107k-node
-- store.

DROP INDEX IF EXISTS idx_nodes_node_id;