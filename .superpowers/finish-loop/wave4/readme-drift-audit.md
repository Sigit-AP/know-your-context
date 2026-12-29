# README drift audit — Wave 4

Scope: `README.md` and `README.id.md` at HEAD `4064f32` (branch `main`).
Method: every row below was checked against a file, a command exit code, or a
committed ledger. Nothing is inferred from the README itself.

Ground-truth commands (all run in `/root/know-your-context` with
`/root/know-your-context/.venv/bin/python`):

| Command | Exit | Output used |
|---|---|---|
| `know-your-context --version` | 0 | `know-your-context 0.3.0` |
| `know-your-context --help` | 0 | 48 subcommands listed |
| `python -c "from know_your_context.ingest.languages import supported_languages; print(len(supported_languages()))"` | 0 | `33` |
| `python -c "from know_your_context.mcp_server import EXPECTED_TOOLS; print(len(EXPECTED_TOOLS))"` | 0 | `17` |
| `python bench/run.py check` | 0 | `check: OK (cases schema, frozen corpus integrity, estimator parity)` |
| `python bench/run.py run --repeats 1` | 0 | `run: OK` |
| `python bench/competitive/run.py check` | 0 | `[check] OK` |
| `pytest tests/ --collect-only` on a clean `git archive HEAD` tree | 0 | `16648 tests collected` |
| `uv lock --check` | 0 | `Resolved 105 packages` |

Benchmark numbers were read from, not retyped from, these committed artifacts:

- `bench/tokens/results/ledger-20261030T200243Z.json`
- `bench/memory/results/locomo-2026-10-27T175435Z.json`
- `bench/codebase/results/ledger-20261117T182024Z.json`
- `bench/institutional/results/institutional-latest.json`
- `bench/competitive/results/ledger-20261101T174703Z.json`
- `docs/recovery/w7-superpower.md`

## Drift table

| # | Claim in README (EN and ID carry the same text) | Real value / evidence | Verdict |
|---|---|---|---|
| 1 | Project name `Know Your Context`, package `know-your-context` | `pyproject.toml:6` `name = "know-your-context"` | CORRECT |
| 2 | Version `0.3.0` (originally only implicit via a PyPI badge, which was removed; the install snippet now prints it) | `pyproject.toml:7` `version = "0.3.0"`; `--version` prints `know-your-context 0.3.0` | CORRECT |
| 3 | `pip install know-your-context` | `https://pypi.org/pypi/know-your-context/json` → **404**; `https://pypi.org/simple/know-your-context/` → **404**; `pip download know-your-context==0.3.0` → `No matching distribution found`. The published distribution is **`know-your-soul` 0.3.0** (`pypi.org/pypi/know-your-soul/0.3.0/json` → 200; wheel `know_your_soul-0.3.0-py3-none-any.whl`; `entry_points.txt` → `know-your-soul = know_your_soul.cli:main`; the wheel contains `know_your_soul/` and no `know_your_context/`) | STALE |
| 4 | PyPI badge → `pypi.org/project/know-your-context/` | Same 404. The only live page is `pypi.org/project/know-your-soul/`, a different module name. Badge removed rather than repointed, because a badge naming another package misleads at a glance | STALE |
| 5 | Console script `know-your-context` | `pyproject.toml:21` `know-your-context = "know_your_context.cli:main"` — true for a source/editable install; the PyPI artifact ships `know-your-soul` instead | CORRECT (source) / see #3 |
| 6 | Install from source: `git clone … && uv sync --frozen` | `uv sync --frozen` path documented in `pyproject.toml`; `uv lock --check` exits 0 | CORRECT |
| 7 | Requires Python 3.14 | `pyproject.toml:9` `requires-python = ">=3.14,<3.15"` | CORRECT |
| 8 | Rust kernel optional, Python fallback byte-identical "verified by test" | `kernel-rust/Cargo.toml` exists; `tests/test_kernel_rust.py:90,106,127` assert byte-identical artifacts and CLI stdout | CORRECT |
| 9 | Three pillars: Knowledge / Code intelligence / Auditable memory | `pyproject.toml:8` description and `src/know_your_context/__init__.py` docstring state the same three pillars | CORRECT |
| 10 | "This pillar is ours; nobody else ships it" (auditable memory) | `bench/competitive/results/ledger-20261101T174703Z.json`: `rollback-byte-exact`, `audit-chain-verify`, `relearn-quarantine-flow`, `secret-quarantine-scan` → `OK` for KYC, `NOT_SUPPORTED` for both codegraph and graphify (66 of 162 entries) | CORRECT |
| 11 | "measured: 466× fewer tokens on a 52-file mixed corpus" | `bench/tokens/results/ledger-20261030T200243Z.json`: `large.files=52`, `reduction_ratio=466.39` | CORRECT |
| 12 | Token table: 6 / 8,940 / 321 / 27.9× / 100%; 26 / 62,442 / 320 / 195.4× / 87%; 52 / 151,606 / 325 / 466.4× / 97% | Same ledger: small `321.0 / 27.85 / 1.0`; medium `319.5 / 195.44 / 0.8704`; large `325.062 / 466.39 / 0.9667` (rounded values match) | CORRECT |
| 13 | "recall@10 = 0.5433 … 1,982 questions" | `bench/memory/results/locomo-2026-10-27T175435Z.json`: `recall_at_10_full = 0.5419` (n_full 1982), `recall_at_10_sample300 = 0.5433`. The 0.5433 figure is the 300-question sample | STALE |
| 14 | Code retrieval: symbol lookup 15/15 top-1, call hierarchy 7/7 exact | `bench/codebase/results/ledger-20261117T182024Z.json` `summary`: `lookup_top1_ok=15/15`, `hierarchy_exact=7/7` | CORRECT |
| 15 | "zero extraction failures" on the codebase bench | Same ledger: 120 `failed_files` total — 119 `UNSUPPORTED_MEDIA_TYPE` (unregistered extensions such as `.yml`, `.png`, `license`) and 1 `FILE_TOO_LARGE` (`tree-sitter-python src/parser.c`) | STALE |
| 16 | Group commit raises write throughput 7.04× | `docs/recovery/w7-superpower.md:130` — A/B 240 writes/arm: off 20.42 s vs on 2.90 s → 7.04× | CORRECT |
| 17 | Spammer at 10× costs polite agents 14.2% throughput | `docs/recovery/w7-superpower.md:125` — 85.8% retained (15.0/s → 12.9/s); 100−85.8 = 14.2% | CORRECT |
| 18 | kill -9 mid-burst loses zero acknowledged writes | `docs/recovery/w7-superpower.md:127` (12 acknowledged writes, 0 lost, chain ok) | CORRECT |
| 19 | "50 agents, 16 operations mixed" | `tests/test_serve_gates.py:145` `test_sixteen_ops_fifty_agents_with_latency_per_lane`; `serve/daemon_config.py:46` `DEFAULT_MAX_AGENTS = 50` | CORRECT |
| 20 | "8/8 kernels pass correctness" (graph algorithms) | `bench/institutional/results/institutional-latest.json` `summary`: `kernels_passed=8`, `kernels_available=8`, `kernels_skipped=2`, `kernels_total=10`. BFS and SSSP are skipped with recorded reasons | STALE |
| 21 | "across 19 languages" / "Nineteen programming languages" | `ingest/languages.py` `LANGUAGES` → 33 entries; `docs/architecture.md:47` states 33 | STALE |
| 22 | Store schema `v4` in the How It Works diagram | `src/know_your_context/store.py:82` `SCHEMA_VERSION = 6`; a fresh store records migrations 1–6 | STALE |
| 23 | "Twelve export formats" (lists 11 items) | `exporters/builtin.py:114` `FORMAT_ALIASES` → 13 names (`adjacency, book, cytoscape, d3force, dot, gexf, graphml, html, mermaid, node-index, svg, tabular, tgf`); `export --formats all` wrote 22 artifact files | STALE |
| 24 | "all hashed into the generation manifest" | `projection.py:1327` writes `manifest["export_artifacts"]` only when an export registry is wired to the projector; the default `GraphProjector` has none, and `export` writes outside the generation dir. What every run does produce is the per-artifact `sha256` list in the command's own JSON summary (`ops/export_cli.py:143-170`) | UNSUPPORTED |
| 25 | Web view: "Seven tabs" with a 7-row table | `serve/webview_assets/index.html` has 14 `data-tab` buttons: graph, search, activity, analytics, codeintel, proposals, debt, extractions, metrics, audit, exports, contracts, system, setup. Health is a segment inside System, not a tab | STALE |
| 26 | "Health — 11 fail-closed self-checks" as a tab | Health is a segment of the System tab, not a tab of its own; the count is conditional (see #27) | STALE |
| 27 | `diagnose` = "11 self-checks, exit code reflects health" | The exit-code half is right (`ops/diagnose.py:113` `exit_code` returns 1 iff any error finding). The count is conditional: 7 checks with no projection, 11 with one | STALE |
| 28 | Web view security: token in URL, session cookie, anti-DNS-rebinding, no CORS | `serve/webview.py:6,17,501,546`; no `Access-Control-*` header anywhere in `src/` | CORRECT |
| 29 | MCP: fourteen frozen ops + `ingest_file`/`ingest_directory` + `submit_extraction` | `mcp_server.EXPECTED_TOOLS` → 17 names (14 + 2 + 1) | CORRECT |
| 30 | `docs/integration/hermes.md` link | File exists (8.1 KB) | CORRECT |
| 31 | Screenshot paths `docs/assets/screenshots/tab-graph.png`, `tab-analytics.png` | Both present (111 KB / 71 KB) | CORRECT |
| 32 | Kill switches `KNOW_YOUR_CONTEXT_NO_GROUP_COMMIT`, `KYS_DISABLE_RUST_KERNEL` | `ops/switches.py:132,137` | CORRECT |
| 33 | Layered config: defaults → TOML → env → CLI; `config describe` prints provenance | `ops/config.py` docstring; live `config describe` printed 25 keys with a `source` column | CORRECT |
| 34 | Security: no-AI boundary, outbound sockets denied, MCP refuses provider credentials | `runtime_guard.py` `install_socket_guard`/`deny_outbound_sockets`; `mcp_server.py:1218` `verify_runtime(strict_env=True)` | CORRECT |
| 35 | "CI runs bandit and pip-audit as blocking gates" | `.github/workflows/ci.yml:110,113` | CORRECT |
| 36 | CLI table verbs (`query`, `get-node`, `ingest-directory`, `submit-extraction`, `serve --daemon\|--proxy\|--socket\|--http`, `backup`, `relearn-apply`, …) | All present in `--help` | CORRECT |
| 37 | CLI table covers the command surface | `--help` lists 48 verbs; the table omits existing first-class ones: `codeintel`, `provenance`, `debt`, `setup`, `doctor`, `lifecycle`, `watchtower`, `migrate`, `capability`, `daemon`, `apply-ingest`, `health` | MISSING |
| 38 | "uv run pytest -q # 6,830 tests" | Clean `git archive HEAD` tree: `16648 tests collected` (the working tree currently collects 11,380 + 18 errors only because an unrelated untracked `tests/__init__.py` shadows the suite's bare-style helper imports) | STALE |
| 39 | `uv run python bench/run.py run # 24/24 accepted` | Ran live: exit 0, ledger records 24 cases, all `accepted` | CORRECT |
| 40 | "All numbers come from committed, reproducible benchmark suites" | `bench/tokens`, `bench/memory`, `bench/codebase`, `bench/institutional`, `bench/competitive` result artifacts are tracked by git | CORRECT |
| 41 | "every suite is deterministic and offline" | `bench/memory/run.py:122` fetches `locomo10.json` from GitHub on `download`; `bench/competitive` needs the codegraph and graphify CLIs installed. Neither is offline on a cold checkout | UNSUPPORTED |
| 42 | Competitive benchmark subsystem mentioned at all | `grep -i "competitive\|competitor\|codegraph\|graphify" README.md README.id.md` → no matches, while `bench/competitive/` ships `run.py` (58 KB harness), `diff_tasks.py` (30 KB, 11 differentiator drivers), and 3 committed ledgers with reports | MISSING |

### Correction found while writing the patch

`git ls-files bench/competitive` returns **8** paths: `run.py`, `diff_tasks.py`,
and the six files under `results/`. Everything else in that directory —
`levels.py`, `corpus_builder.py`, `adapters/`, `preflight/`, `quality/`, `loop/`,
`corpus/`, `verifier.py`, `wave0-manifest.schema.json` — is **untracked**
(`git status --porcelain` shows them as `??`). A first draft of the README
section described those modules as shipped; that was wrong. The section now
documents only what a fresh clone actually contains. `bench/competitive/run.py
check` was run from a clean `git archive HEAD` tree and exits 0, so the
committed harness is genuinely self-sufficient for `check`:

```
[check] codegraph: SKIP: cli not found on PATH and $CODEGRAPH_BIN unset (install: npm install -g @colbymchenry/codegraph)
[check] graphify: available (graphify 0.9.91)
[check] dataset: present, 16 frozen queries
[check] OK
```

Two further corrections caught in the same pass:

- `run --strict` **exits 1** whenever any task is `NOT_SUPPORTED`, which in this
  repository is always. The README documents the plain `run` verb and explains
  what `--strict` does, rather than presenting `--strict` as the normal command.
- `diagnose` does not unconditionally run 11 checks. Verified live: **7** on a
  store with no projection (`file_permissions, hash_chain, migrations,
  projection_pointer, publish_capacity, stale_journals, store_select`) and
  **11** once a projection exists (adding `manifest_load, manifest_vs_disk,
  watermark_consistency, validator`). Both READMEs now say "7 with no
  projection up to 11 with one".

## Counts

| Verdict | Rows |
|---|---|
| CORRECT | 25 |
| CORRECT for source install, wrong for PyPI (#5) | 1 |
| STALE | 12 |
| MISSING | 2 |
| UNSUPPORTED | 2 |
| **Total** | **42** |

(The PyPI-name problem in #5 is carried by #3 and #4. #26 and #27 are the same
diagnostics count seen from two angles: #26 is where the count appeared as a tab,
#27 is the `diagnose` verb in the Quickstart. One change fixes both.)

## What changed, per file

`README.md` — 11 targeted edits, no rewrite:

1. Removed the PyPI badge that pointed at a 404 URL.
2. Install section: replaced `pip install know-your-context` with the truth
   (not on PyPI, source install, what `know-your-soul` actually is).
3. 19 → 33 languages (two places: pillar list and Key Features).
4. `diagnose` comment: dropped the hard-coded "11".
5. "every suite is deterministic and offline" → deterministic, with the
   dataset/CLI caveats stated.
6. Memory recall: split the 300-sample figure from the full-1,982 figure.
7. Code retrieval: replaced "zero extraction failures" with the real 120
   refusals and their reason split.
8. Graph algorithms: "8/8 kernels" → "8/8 available kernels" plus the two
   skipped ones.
9. Twelve → thirteen export formats, listing all thirteen, and corrected the
   manifest claim to the per-run JSON summary.
10. Web view: 7 tabs → the real 14, with Health moved into the System segment.
11. Schema v4 → v6; CLI table extended with the 12 verbs it was missing; test
    count 6,830 → 16,648 with the clean-checkout note.

Plus one new section, `## The Competitive Benchmark`, and a TOC entry for it.

`README.id.md` — the same 11 edits and the same new section in natural
Indonesian. Structural parity verified: 15 `##` headings each, 45 table rows
each, 10 code fences each, 1 `<details>` each. Normalised numeric tokens are
identical apart from one spelled-out Indonesian number ("Keenam puluh enam" for
"66").

Audit artifact: `.superpowers/finish-loop/wave4/readme-drift-audit.md`.

## Notes that stay unfixed on purpose

- **PyPI project rename.** Renaming the published PyPI project to
  `know-your-context` is a release/owner action, not a documentation edit. The
  README now states the published name truthfully instead of a URL that 404s.
- **`bench/README.md` suite count.** It says "Six reproducible … suites" while
  `bench/` also contains `serve/`, `scorecard/`, `verdict/`, `corpus/` and
  `results/`. Out of scope for this wave (README.md/README.id.md only);
  recorded here so the next docs wave picks it up.
- **`bench/codebase` regression gate is currently red.** The two newest ledgers
  report `gate.ok = false` on node/edge/ref drift against `baseline.json`
  (`requests: edges 2894 != baseline 2922`). The README does not claim that
  gate passes, so no claim was changed — but the published 15/15 and 7/7 come
  from those same ledgers and should be re-run after the baseline is
  reconciled.
- **Competitive L1–L6 status is `STAGED_NOT_ADMITTED`**
  (`docs/research/admission-wave-current-status.md`). No competitive result may
  be claimed from the current tree; the README section added in this wave says exactly
  that and cites the committed 2026-11-01 ledger as the last historical run.
