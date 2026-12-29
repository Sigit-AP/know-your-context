# Wave-1 CLI contract artifact — three-product command surface

**Scope:** verify that the three benchmarked products have a real, runnable command surface — without ingesting, indexing, stressing, or executing any source.
**Repo:** `/root/know-your-context` @ `4064f32e9e79abe3ca0e9195f4373511894faf60` (dirty tree, unchanged by this work).
**Artifact:** `wave2/cli-contracts.json` (machine-readable, 84 KB). Every quoted string in it is asserted to appear verbatim in a captured command output (311 strings checked, 0 mismatches).

> Delivered under `wave2/` because the wave-1 attempt produced no file; nothing in wave1/ was touched, and the only files written here are this report and its JSON sibling.

---

## Verdict table

| Product | Runnable | Version | `--help` | Ingest-command confidence | Stats confidence | State isolation | Network |
|---|---|---|---|---|---|---|---|
| know-your-context | **YES** — absolute path only, **not on PATH** | `know-your-context 0.3.0` (exit 0) | `usage: know-your-context [-h] [--version] [--store STORE]` (exit 0) | INFERRED_FROM_HELP | **OBSERVED** (`health`/`metrics`/`diagnose`, exit 0) | **FULLY_REDIRECTABLE** | none in ingest/query path |
| Graphify | **YES** — on PATH | `graphify 0.9.91` (exit 0) | `Usage: graphify <command>` (exit 0) | INFERRED_FROM_HELP | **UNSUPPORTED** (no status verb) | redirectable via `--out`, **defaults inside corpus** | conditional (`--code-only` = local) |
| CodeGraph | **YES** — via npm bundle, **not on PATH** | `1.6.2` (exit 0) | `Usage: codegraph [options] [command]` (exit 0) | INFERRED_FROM_HELP | **OBSERVED** (`status --json`, exit 0) | **NOT redirectable** — index inside corpus | **telemetry on by default** |

No product is a dead end. All three answer `--version` and `--help` with exit 0. The confidence column is honest: ingest was never executed, so every ingest shape is read from help text, not from a successful run.

---

## Per-product detail

### know-your-context 0.3.0

- **Executable:** `/root/know-your-context/.venv/bin/know-your-context`. `command -v know-your-context` → exit 1, empty. Console script confirmed via `importlib.metadata`: `know-your-context = know_your_context.cli:main`, dist `know_your_context-0.3.0.dist-info`.
- **Surface:** 48 advertised subcommands, each with a working `<sub> --help` (48/48 exit 0). Full list in the JSON.
- **Ingest (INFERRED_FROM_HELP):**
  `know-your-context --store <state>/kyc.sqlite3 --output-root <state>/projection ingest <corpus_dir> --apply --json`
  `--apply` is the documented ingest → apply → query path; without it the run is proposal-only. Contract-v3 variant: `ingest-directory <dir> --recursive --max-files N`.
- **Query (OBSERVED):** `query` takes a **JSON payload**, not a free-text argv token.
  `know-your-context --store <state> --output-root <state> query '{"purpose":"...","token_budget":256}'` → exit 0, `"routing":"no_match"` on an empty store. Omitting the payload → `VALIDATION_ERROR` exit 2 (`purpose: Field required; token_budget: Field required`). Symbol-level queries go through `codeintel callers-of|callees-of|impact|dependency-path|co-change|boundary-violations` (INFERRED_FROM_HELP).
- **Stats (OBSERVED):** `health`, `metrics`, `diagnose` all exit 0 with JSON on stdout. There is **no** `status`/`stats` verb (0 matches in help).
- **State:** fully redirectable. Store at `--store`, projection at `--output-root`; defaults are CWD-relative (`know-your-context.sqlite3`, `know-your-context-projection`). No global index. All four read probes ran with both pointed into a throwaway temp dir.
- **Network:** none in this path — zero `requests`/`httpx`/`aiohttp` imports package-wide, no network imports in `ingest/`, `extraction/`, `resolve/`, `projection/`. Sockets are AF_UNIX IPC + loopback only; `runtime_guard.SocketGuard` denies outbound AF_INET by design.
- **Containment caveat (matters for the harness):** `ingest-file`/`ingest-directory` resolve against the process CWD as the ingestion root (`run_ingest_verb(ingestion_root=os.getcwd())`). The `ingest` verb resolves the given path directly with no CWD containment. Pick the verb accordingly, or `cd` deliberately.

### Graphify 0.9.91

- **Executable:** `/usr/local/bin/graphify` → `/opt/graphify-venv/bin/graphify` (console script, `#!/opt/graphify-venv/bin/python3`, `from graphify.__main__ import main`). On PATH.
- **Surface:** 46 advertised subcommands. **Subcommand `--help` is broken as a convention:** most print `Run 'graphify --help' for full usage.` (exit 0), while `query --help`, `explain --help` actually *execute* and fail with `error: graph file not found` (exit 1), `path --help` prints a usage string to stderr (exit 1), and `uninstall --help` errors with `unknown uninstall option '--help'` (exit 1). There is no `graphify help` verb (`unknown command 'help'`, exit 1). Documented shape comes only from top-level `--help`.
- **Ingest (INFERRED_FROM_HELP):** `graphify extract <corpus_dir> --code-only --out <state_outside_corpus>`
  `--code-only` = local AST, no API key, skips doc/paper/image files. Incremental variant: `graphify update <dir>`.
- **Query (INFERRED_FROM_HELP):** `graphify query "<question>" --graph <out>/graphify-out/graph.json`. Observed failure mode with no graph: exit 1, `error: graph file not found: <dir>/graphify-out/graph.json`.
- **Stats: UNSUPPORTED.** No `status`/`stats`/`report` verb exists (0 matches; no dispatch branch). Nearest equivalents: `god-nodes --json`, `benchmark [graph.json]`, `diagnose multigraph`.
- **State:** **defaults inside the corpus.** `out_root = --out or target`, then `graphify_out = out_root/"graphify-out"`, created with `mkdir(parents=True)`. Pass `--out` to keep a corpus immutable. No global index unless `--global` (~/.graphify/global-graph.json).
- **Network:** conditional. `needs_llm = bool(semantic_files) or dedup_llm`; a code-only corpus needs no key (source comment: "A code-only corpus needs no key"). No LLM keys are set in this environment. Query logging is opt-in/off by default ("no-telemetry posture"). Avoid `add`, `clone`, `check-update` in a baseline.

### CodeGraph 1.6.2

- **NOT on PATH.** `command -v codegraph` → exit 1 from both `/tmp` and `/root/src/codegraph`. No entry in `/root/src/codegraph/node_modules/.bin`; global npm bin holds only node/npm/npx.
- **Two distinct installations, only one is the working CLI:**
  1. **Npm install (RUNNABLE, use this):** `/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph` → `../@colbymchenry/codegraph/npm-shim.js`. The shim execs the bundled `@colbymchenry/codegraph-linux-x64` bundle, whose bundled Node is **v24.16.0** — inside the declared `>=20 <25` range.
  2. **Source checkout `/root/src/codegraph` (NOT directly runnable on host Node):** `dist/` present, `node_modules/` present, `dist/bin/codegraph.js` present and mode 755 — so this is **not** a build problem. But running `node dist/bin/codegraph.js --version` on host **Node v26.12.1** exits 1 with CodeGraph's own guard: `[CodeGraph] Unsupported Node.js version: 26.12.1 … CodeGraph WILL crash on this Node version mid-indexing`. Declared `engines.node` is `>=20.0.0 <25.0.0`. Declared build command: `npm run build` (`tsc && npm run copy-assets && npm run build:ui && node -e "…chmodSync('dist/bin/codegraph.js', 0o755)"`) — **not needed and not run**; the same entry point works when launched by the bundled Node 24 (`node $BUNDLE/node --liftoff-only dist/bin/codegraph.js --version` → `1.6.2`, exit 0).
- **Verdict: `RUNNABLE_VIA_BUNDLED_NODE`** — not `NOT_INSTALLED`, not `NOT_RUNNABLE_BUILD_REQUIRED`.
- **Surface:** 22 advertised subcommands (incl. the meta `help`), all `<cmd> --help` at exit 0.
- **Ingest (INFERRED_FROM_HELP):** `codegraph init <corpus_dir> -y` (creates `.codegraph/`, builds index) or `codegraph index <dir> --quiet`.
- **Query (INFERRED_FROM_HELP):** `codegraph query "<search>" -p <corpus_dir> [--limit N] [--kind K] [--json]`. Unindexed target → exit 1, `✗ CodeGraph not initialized in <dir>`.
- **Stats (OBSERVED):** `codegraph status <dir> --json` → exit 0, `{"initialized":false,"version":"1.6.2","projectPath":"…","indexPath":"<dir>/.codegraph","lastIndexed":null}`. Non-destructive: the directory listing was byte-identical before and after.
- **State:** **not redirectable.** Index lives at `<project>/.codegraph/codegraph.db` (FTS5). No flag or env var relocates it.
- **Network:** **telemetry is ON by default.** `codegraph telemetry status` → `Telemetry: enabled (your saved choice)`; `/root/.codegraph/telemetry.json` has `"enabled": true, "consent_source": "default-notice"`. The queue file already contains `cli_command` events — **including events this probe run added** (`status`, `query`). Set `CODEGRAPH_TELEMETRY=0` or `DO_NOT_TRACK=1` for any measured run.

---

## Bench preflight audit (read-only; none of these files modified)

Running the existing preflights against the real installations exposed two bugs that would silently block a real baseline:

| Module | Observed result | Cause |
|---|---|---|
| `preflight/kyc.py` | `status: REFUSED`, `MISSING_REQUIRED_COMMAND`, missing `["know-your-context","codegraph"]` | `_command_capability` uses `shutil.which(name)`; both work only by absolute path, so a working install reads as absent. |
| `preflight/graphify.py` | `available: True`, version `graphify 0.9.91`, commit `10130e79…` | OK — but only because an explicit executable path is supplied. |
| `preflight/codegraph.py` | `status: MISSING`, `reason: required runtime assets are missing`, `checks: ('/root/src/codegraph/dist/schema.sql',)` | **Wrong asset path.** The build copies `src/db/schema.sql` → **`dist/db/schema.sql`**; `dist/schema.sql` never exists. `dist/extraction/wasm` is present. A correctly built checkout is rejected. Secondary: its version probe invokes the `#!/usr/bin/env node` entry point, so host Node 26 trips CodeGraph's own guard. |

Both defects are recorded in the JSON under `bench_preflight_audit`, with `not_modified: true`. I did not edit them — the task boundary says not to.

---

## Probe discipline (what was and wasn't run)

- **Run:** `--version`, `--help`, `<sub> --help` / `help <sub>` for all 116 advertised subcommands; `codegraph telemetry status`; `command -v`; `ls`/`cat` on package metadata; four KYC read verbs and two CodeGraph status calls against a **throwaway temp store**.
- **Never run:** any `ingest`, `index`, `extract`, `init`, `update`, `uninstall`, `install`, `upgrade`; any query against a real corpus; any benchmark; any build; any package install; any git mutation.
- **`--dry-run`:** not advertised by any of the three (0 matches across all captured help), so none was attempted.
- **Timeouts:** 20 s (PATH lookups), 30 s (KYC/Graphify metadata), 60 s (CodeGraph, bundled runtime). No probe timed out; the slowest was 1093 ms.
- **Isolation:** behavioural probes ran in `mkdtemp` with explicit `--store`/`--output-root`, then the directory was removed. The repo tree is byte-identical; `git status` unchanged, HEAD still `4064f32`.

---

## The single biggest blocker for a real L1 serial baseline

**The harness cannot resolve its own executables, and its CodeGraph gate rejects a correct install.**

Concretely: 2 of 3 products are not on PATH (`know-your-context`, `codegraph`), so `preflight/kyc.py` refuses outright; and `preflight/codegraph.py` hard-fails on `/root/src/codegraph/dist/schema.sql`, a path the project's own build script never creates. Every product actually runs — the blockers are resolution and a wrong asset path, not missing capability. Fix those two things (absolute executable paths + `dist/db/schema.sql`) and the L1 baseline can start.

Close behind, and worth fixing in the same pass: **corpus mutability.** Graphify writes `graphify-out/` inside the target by default and CodeGraph always writes `.codegraph/` inside the project. "Identical bytes per level" therefore requires one corpus copy per product (or `graphify --out`), plus `CODEGRAPH_TELEMETRY=0` so telemetry doesn't touch the network mid-measurement.