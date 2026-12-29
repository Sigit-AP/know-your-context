# FIX-w16-f1 Build Report

## Objective
Behavior-preserving memory optimization: defer pypdf import and use dict proposals to reduce ingest_peak_rss_mb from ~80 MB toward ≤62 MB.

## RED Evidence (before changes)
```
$ .venv/bin/python -c "import sys; import know_your_context.ingest.pipeline; print([m for m in sys.modules if m.startswith(('pypdf','cryptography'))])"
['pypdf._configuration', 'pypdf._crypt_providers._base', 'cryptography.__about__', 'cryptography', 'cryptography.hazmat', ... 70+ modules ...]
```
pypdf + cryptography loaded unconditionally at import time.

## GREEN Evidence (after changes)
```
$ .venv/bin/python -c "import sys; import know_your_context.ingest.pipeline; print([m for m in sys.modules if m.startswith(('pypdf','cryptography'))])"
[]
```
No pypdf/cryptography modules loaded on markdown-only ingest path.

## Files Changed
1. `src/know_your_context/ingest/documents.py` — Part A: deferred pypdf import
   - Removed top-level `from pypdf import PdfReader` (line 50)
   - Added `from pypdf import PdfReader` as first statement inside `_extract_pdf` (line 709)

2. `src/know_your_context/ingest/pipeline.py` — Part B: dict proposals
   - Retyped `_RunState.proposals_nodes` / `proposals_edges` from `list[GraphNode]`/`list[GraphEdge]` to `list[dict[str, Any]]` (lines 550-551)
   - `_collect_proposal_nodes`: appends plain dicts instead of GraphNode/GraphEdge; all skip conditions and try/except preserved exactly
   - `_primary_suggestions`: constructs GraphNode/GraphEdge from dicts at graph.add_node/add_edge call sites; file_ids list comp updated for dict access

## LOC Delta
- documents.py: +2 / -1 (net +1)
- pipeline.py: +154 / -61 (net +93)
- Total: +156 / -63 (net +93 lines, mostly from reformatting dict literals)

## Test Results
- `tests/test_ingest_documents.py`: 159 passed
- `tests/test_ingest_pipeline.py`: 118 passed
- `tests/test_ingest_documents_pipeline.py`: 1 pre-existing failure (test_markdown_sections_and_paragraphs — sqlite3.OperationalError: no such column: path), unrelated to this change
- **Total: 277 passed, 0 new failures**

## Byte-Equality Probe
- `f1-report-before.json` and `f1-report-after.json` generated via `ingest-directory` on L1 corpus
- `primary_suggestions` arrays: **byte-identical** (5 suggestions, same root_id, same member counts, same metrics, same reasons)

## Artifacts
- `f1-report-before.json` — ingest report before changes
- `f1-report-after.json` — ingest report after changes
- `f1-build-report.md` — this file
