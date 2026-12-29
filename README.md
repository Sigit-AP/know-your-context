<div align="center">

**🇬🇧 English** | [🇮🇩 Bahasa Indonesia](README.id.md)

# Know Your Context

**Context for agents, built on three pillars — multi-modal knowledge, deterministic code intelligence, and auditable memory. All local. No model inside.**

[![CI](https://github.com/Sigit-AP/know-your-context/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Sigit-AP/know-your-context/actions/workflows/ci.yml)
[![Python 3.14](https://img.shields.io/badge/python-3.14-blue)](https://www.python.org/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue)](LICENSE)

</div>

## Contents

- [Why](#why)
- [Install](#install)
- [Quickstart](#quickstart)
- [Benchmarks](#benchmarks)
- [Key Features](#key-features)
- [The Web View](#the-web-view)
- [How It Works](#how-it-works)
- [CLI Reference](#cli-reference)
- [MCP Tools](#mcp-tools)
- [Configuration](#configuration)
- [Security](#security)
- [Development](#development)
- [The Competitive Benchmark](#the-competitive-benchmark)
- [License](#license)

## Why

Agents re-read the same documents every session and pay full token price for
it. Worse, what an agent learns today is gone tomorrow — nothing is scored,
versioned, or auditable.

Know Your Context is the memory that fixes both. It answers from a local graph
instead of the raw corpus (**measured: 466× fewer tokens on a 52-file mixed
corpus**), every answer carries provenance and an audit id, and the store
behaves like a disk — writes land immediately and pass a mandatory,
deterministic post-write auto-review, with byte-exact rollback.

The boundary is hard and enforced at runtime: no model, no embeddings, no
provider calls inside. The AI stays on the agent side. This is the part that
never guesses.

> Agents with vision models are not locked out: they read images or scanned
> PDFs on their side, then submit the extraction through the `submit_extraction`
> contract — hash-bound to the source file, tagged `agent-extracted`, screened
> by the deterministic auto-review. The product itself never calls a model.

Know Your Context gives an agent its context from three pillars:

- **Knowledge** — multi-modal knowledge across domains: markdown,
  PDFs, plain text, and images or scanned documents via external-agent
  extraction (the `submit_extraction` contract).
- **Code intelligence** — deterministic code understanding: AST extraction,
  symbol lookup, call hierarchy, across 33 languages.
- **Auditable memory** — a learning memory that is deterministic, scored,
  versioned, and rollback-exact. This pillar is ours; nobody else ships it.

## Install

**Requires:** Python 3.14

The current package is `know-your-context` (console script `know-your-context`).
It is not on PyPI yet: `pypi.org/pypi/know-your-context/json` returns 404. The
only published distribution is `know-your-soul` 0.3.0, the pre-rename release
that still ships the `know_your_soul` module and the `know-your-soul` command.
Until the rename is published, install from source:

```bash
git clone https://github.com/Sigit-AP/know-your-context.git
cd know-your-context
uv sync --frozen
.venv/bin/know-your-context --version    # know-your-context 0.3.0
```

The Rust extraction kernel is optional. Installations without a Rust toolchain
fall back to the Python extractor automatically — the two engines produce
byte-identical graphs (verified by test).

## Quickstart

```bash
# record knowledge (audited, scored)
know-your-context --store demo.sqlite3 log-event \
  '{"node_id":"n1","parent_id":"p1-root","domain":"P1",
    "summary":"Always verify before claiming done",
    "provenance":["context://demo"],"source_version_id":"demo-v1"}'

know-your-context --store demo.sqlite3 rebuild
know-your-context --store demo.sqlite3 query \
  '{"purpose":"verify before claiming done","token_budget":400}'

# ingest code and documents (disk-mode writes, contracts v3/v5)
know-your-context ingest-directory ./my-project
know-your-context watch ./my-project --interval 2

# see everything
know-your-context webview                 # interactive web view, loopback + token
know-your-context serve --daemon          # 50-agent superpower server
know-your-context report                  # god nodes, surprising connections, questions
know-your-context diagnose                # self-checks, exit code reflects health
```

## Benchmarks

All numbers come from committed, reproducible benchmark suites in `bench/`.
Every suite is deterministic; the ones that need a dataset or a competitor CLI
say so where they are described.

**Token reduction** (`bench/tokens/`, pinned mixed corpus, frozen estimator):

| Corpus size | Files | Raw tokens | Tokens per answer | Reduction | Rubric coverage |
|---|---|---|---|---|---|
| Small | 6 | 8,940 | 321 | 27.9× | 100% |
| Medium | 26 | 62,442 | 320 | 195.4× | 87% |
| Large | 52 | 151,606 | 325 | **466.4×** | 97% |

**Memory retrieval** (`bench/memory/`, real LOCOMO dataset, fetched and
sha256-verified on first run, 5,882 turns / 1,982 questions): recall@10 =
**0.5433** on the seeded 300-question sample, **0.5419** over the full 1,982.

**Code retrieval on real repositories** (`bench/codebase/`, pinned
psf/requests + chalk + tree-sitter-python): symbol lookup **15/15 top-1**,
call hierarchy **7/7 exact** against manually verified ground truth. The 120
files the pipeline refuses are recorded by reason, not hidden: 119
unregistered extensions (`.yml`, `.png`, a bare `license`) and one
`FILE_TOO_LARGE` (`src/parser.c`).

**Multi-agent load** (50 agents, 16 operations mixed, measured): group commit
raises write throughput **7.04×**, a spammer at 10× costs polite agents 14.2%
throughput (85.8% retained), kill -9 mid-burst loses **zero** acknowledged
writes.

**Graph algorithms** (`bench/institutional/`, GAPBS/LDBC-Graphalytics style):
**8/8 available kernels pass** correctness against reference implementations.
BFS and SSSP are reported as skipped with a written reason rather than scored
zero.

**Competitive** (`bench/competitive/`, head-to-head against codegraph and
graphify on the same pinned corpus): see the section at the end of this file.

## Key Features

**Deterministic where it counts.** Same input, same artifact size, page count and
ordered knowledge content, every run — across two extraction engines (Rust + Python),
across processes, across hash seeds. The store also carries a tamper-evident audit
ledger (timestamps, invocation ids), so five provenance tables differ by design and
the file bytes are *not* identical — they cannot be without falsifying provenance.
If a size, page count or knowledge number changes, the input changed.

**Knowledge ingestion.** Structure-aware markdown, PDF text layers, and plain
text. Scanned PDFs are flagged honestly (`no_text_layer`) instead of being
faked, and agents with vision models submit image/scanned extractions through
`submit_extraction` — hash-bound, auto-reviewed, capped at the
`agent-extracted` tier.

**Code intelligence.** Thirty-three programming languages via tree-sitter: a Rust
kernel does the hot path and a byte-identical Python fallback covers the rest.
FTS5 symbol lookup, call hierarchy, and token-budgeted retrieval over the
resulting graph.

**A hierarchy that knows itself.** Primary nodes hold single responsibilities,
descend to arbitrary depth, and connect to other primaries through bridges.
The graph tells you when a child subtree needs improvement — as a proposal,
never a silent rewrite.

**Disk-mode writes, auto-reviewed.** Writes land immediately — no approval
queue. Every change passes a mandatory post-write auto-review (contract v5):
a round-trip verify plus a deterministic scan for prompt injection, secrets,
and active markup. A reject is compensated append-only; the verdicts journal
in the audit trail. The legacy approval flow returns with
`KNOW_YOUR_CONTEXT_MANUAL_GATES=1`.

**External extraction, honestly tiered.** Agents submit vision/LLM extractions
through `submit_extraction`: bound to the source file's sha256, tagged
`agent-extracted` with a lower confidence ceiling, and corroborated or
contradicted by other agents.

**Superpower server.** One detached daemon per store serves up to 50 agents:
a read pool on WAL snapshots, a single writer with group commit, per-agent
token buckets, weighted-fair-queuing lanes, session leases, graceful drain,
and an escalating stop (graceful → forced → SIGKILL + artifact cleanup).

**Analytics and reports.** PageRank, HITS, Katz, Louvain, cycles, bridges,
health scores — plus a composite report (god nodes, surprising connections
with structured explanations, suggested questions that are proven answerable).

**Thirteen export formats.** DOT, Mermaid, CSV, GraphML, GEXF, Cytoscape, D3,
SVG, TGF, adjacency, node index, HTML, and a per-domain markdown book. Every
artifact is round-trip validated and cap-checked, and every run prints its own
sha256, size and version in the command's JSON summary.

## The Web View

`know-your-context webview` starts a loopback-only viewer (token in URL, session
cookie after first load, anti-DNS-rebinding, no CORS). Fourteen tabs:

<p align="center">
  <img src="docs/assets/screenshots/tab-graph.png" alt="Graph tab: interactive radial layout" width="860"/>
</p>

| Tab | What it shows |
|---|---|
| Graph | Interactive canvas — pan/zoom/click for node detail (scores, provenance) |
| Search | FTS5 symbol search with `kind:`/`lang:` filters, plus a browse mode |
| Activity | Live event stream with level/agent filters and active node leases |
| Analytics | Centrality, communities, bridges over the live graph |
| Code Intel | Callers, callees, impact, dependency path, co-change, boundary violations |
| Proposals | Auto-review journal: pass/reject verdicts, split suggestions, review signals |
| Debt | The knowledge debt queue and burn-down |
| Extractions | External extraction submissions and their corroboration status |
| Metrics | Store counts, per-operation latency, publish capacity, health score |
| Audit | The hash-chained event log (redacted), chain verify, health/debt/experience ledgers |
| Exports | In-memory subgraph and node bundles built from the live store |
| Contracts | The frozen operation surface: fourteen ops plus the v3/v4/v5 addenda |
| System | Segments: Health (self-checks, 7 with no projection up to 11 with one), Store (tables, schema versions), Ops (hardware profile, relearn gate, kill switches, config, API routes) |
| Setup | Install progress and the webview on/off lifecycle |

<p align="center">
  <img src="docs/assets/screenshots/tab-analytics.png" alt="Analytics tab" width="700"/>
</p>

## How It Works

```
sources (code, docs, knowledge) ──▶ extractors (Rust kernel / Python fallback)
                                        │  deterministic, capped, fail-closed
                                        ▼
                          SQLite event store (append-only, hash-chained)
                                        │  schema v6, WAL
                                        ▼
                  projection (read model) ──▶ retrieval + analytics + exports
                                        │
              superpower server: 50 agents, lanes, quotas, group commit
```

Writes land immediately as audited events (disk-mode, contract v5). A
mandatory post-write auto-review verifies every change — a round-trip read-back
plus a deterministic injection/secret/active-markup scan; a reject is
compensated append-only. Rollback restores exact pre-apply hashes and scores.
The legacy proposal/approval flow stays available under
`KNOW_YOUR_CONTEXT_MANUAL_GATES=1`.

## CLI Reference

| Command | What it does |
|---|---|
| `query` / `get-node` / `get-subtree` | Read the knowledge graph (token-bounded) |
| `path` / `explain` / `affected` / `god-nodes` | Traversal and analysis verbs |
| `log-event` / `record-outcome` / `evaluate` / `review` | Write + scoring lifecycle |
| `propose-improvement` / `apply-improvement` / `rollback` | Mutation + rollback flow |
| `ingest-file` / `ingest-directory` / `ingest` | Code/document ingestion (contracts v3/v5, disk-mode) |
| `submit-extraction` / `extraction review\|approve\|reject` | External agent extraction (contracts v4/v5) |
| `watch` | Polling watcher, incremental re-ingestion |
| `export` / `analytics` / `report` / `debt` | Formats, deep metrics, composite report, debt queue |
| `codeintel` | Deep code-intelligence queries: callers, callees, impact, path, co-change, boundary |
| `provenance` | Verify the five-link extraction provenance chain of a node |
| `serve --daemon\|--proxy\|--socket\|--http` | Superpower server + adapters |
| `daemon` / `capability` / `lease` | Daemon control, per-agent capability tokens, node leases |
| `webview` | Interactive web view |
| `setup` / `doctor` | First-run install; deep environment and integrity diagnostic |
| `config` / `metrics` / `diagnose` | Ops tooling (layered config, metrics, self-checks) |
| `lifecycle` / `watchtower` / `migrate` | Retention and compaction, multi-store status rollup, schema migrations |
| `backup` / `restore` / `health` / `relearn-scan` / `relearn-apply` | Durability, health probe, and the relearn flow |

## MCP Tools

The MCP server exposes the fourteen frozen knowledge operations
(`knowledge_query`, `knowledge_get_node`, … through `knowledge_god_nodes`)
plus `knowledge_ingest_file`, `knowledge_ingest_directory` (v3), and
`knowledge_submit_extraction` (v4). Setup with Hermes:
[docs/integration/hermes.md](docs/integration/hermes.md).

## Configuration

Layered: defaults → TOML file → environment variables (`KNOW_YOUR_CONTEXT_*`) →
CLI flags. `config describe` prints every key with its provenance; secrets are
redacted on every surface. Kill switches exist for every optimization
(`KNOW_YOUR_CONTEXT_NO_GROUP_COMMIT`, `KYS_DISABLE_RUST_KERNEL`, …).
`KNOW_YOUR_CONTEXT_MANUAL_GATES=1` restores the legacy approval-gated write
flow (contract v4); the default is disk-mode (contract v5).

## Security

- The no-AI boundary is enforced at runtime: provider/vector packages fail
  closed, outbound sockets are denied, and the MCP server refuses to start
  when provider credentials exist in its environment.
- Host allowlist on every request, constant-time key comparison, capped
  bodies, redacted secrets, contained paths.
- CI runs bandit and pip-audit as blocking gates on every push.

## Development

### Agent contract (read first)

`AGENTS.md` at the repo root is the always-on operating contract for every
agent — parent, sub-agent, or CI bot. It embeds four frameworks and the
repository invariants that override convenience:

- **Karpathy** — think before coding, simplicity first, surgical changes,
  goal-driven execution (`docs/frameworks/karpathy.md`).
- **Superpowers** — reproduce → diagnose → fix → verify → review, with quoted
  command output as the only acceptable completion evidence.
- **Matt Pocock** — smallest correct diff, match surrounding style, tests pin
  behaviour not internal structure.
- **PM** — objective, scope, Definition of Done, risks, fail-closed blocker
  policy stated before work starts.

The frameworks live as files, not as on-demand skills: `docs/frameworks/` holds
one document per framework, plus `LEDGER.md` — an append-only record of real
failures and the rule each one produced. Every rule traces to a ledger entry.

Mechanical conformance is enforced, not assumed:

```bash
uv run python tools/framework_gate.py docs/frameworks/records/<task>.json
# exit 0 = preconditions hold, 1 = violations (each named with its rule),
# 2 = malformed record
```

The gate checks that a task states a measurable Definition of Done, proves each
item with a command, admits failed items with a ledger entry, stays inside its
declared scope, reproduces failures before fixing them, and never deletes or
silently skips tests. It does not judge quality — it refuses to certify the
mechanical preconditions of it.

```bash
uv sync --frozen
uv run pytest -q                 # 16,648 tests
uv run pyright
uv run ruff check
uv run python bench/run.py run   # 24/24 accepted
```

Run pytest from a clean checkout: a stray `tests/__init__.py` turns the suite's
bare-style helper imports into collection errors.

The optional Rust kernel builds with [maturin](https://maturin.rs):
`maturin build --release -m kernel-rust/Cargo.toml`.

CI runs the same gates on Ubuntu and macOS, plus bandit, pip-audit, and a
license-attribution guard.

<details>
<summary>Contributing</summary>

Issues and pull requests welcome. Run the full gate suite first. Never add a
model or provider dependency — the runtime guards fail closed. Frozen-contract
behavior changes only with a new contract version.

</details>

## The Competitive Benchmark

`bench/competitive/` runs this product, codegraph, and graphify on the same
pinned corpus and the same query set. It is an improvement loop, not a
scoreboard: every weakness it finds becomes a root-cause fix and a same-level
re-run.

| Path | What it is |
|---|---|
| `bench/competitive/run.py` | The harness, with three verbs: `check` (no-dataset self-checks plus system discovery), `verify` (pinned-dataset integrity, delegated to `bench/codebase`), `run` (full measurement) |
| `bench/competitive/diff_tasks.py` | The differentiator drivers. 11 tasks exercise one capability end to end against a store seeded from the pinned ingest: extraction submit, audit-chain verify, byte-exact rollback, operator-gated apply, watermark read-your-writes, group-commit burst, audited retention, contract-digest verify, relearn quarantine, secret scan, review policy |
| `bench/competitive/results/` | Three committed ledgers with their markdown reports |

The standard six tasks (ingest, cold-start, concurrent, crash, determinism,
tokens) run on four targets (fixture, psf/requests, chalk, tree-sitter-python)
across three systems.

```bash
uv run python bench/competitive/run.py check                    # discovery + self-checks
uv run python bench/competitive/run.py verify                   # pinned-dataset integrity
uv run python bench/competitive/run.py run                      # full measurement
```

`check` is verified to pass from a fresh clone. `run` exits 1 on any
`NOT_SUPPORTED` task with `--strict`; without it, the ledger records the cell
as unsupported.

Current status, stated plainly:

- **The last committed run is dated 2026-11-01**
  (`bench/competitive/results/ledger-20261101T174703Z.json`): 162 entries,
  96 `OK` and 66 `NOT_SUPPORTED`, across 4 targets and 3 systems. All 66
  `NOT_SUPPORTED` entries are the opponent side on differentiator tasks this
  product supports.
- **No new competitive result may be claimed from the current tree.** The L1–L6
  admission wave is `STAGED_NOT_ADMITTED`
  (`docs/research/admission-wave-current-status.md`): the L4 ancestor manifests
  and the admission signature are absent, so the runner is required to fail
  before it invokes any product adapter. A missing cell stays missing.
- **`5×` / `500%` is a per-metric target, never a product claim.** A ratio
  against a zero or absent opponent value has no denominator, so no ratio is
  reported at all.

The harness needs the codegraph and graphify CLIs installed and version-checked
before a cell can be measured; when one is missing that cell is skipped with the
install command in the log rather than filled with an estimate.

## Level 1 — where it stands

L1 is **open**: 6 of its 10 CLOSED-WON conditions hold, and the four that do not
are the ones that matter — KYC is third on the primary metric (SWE-bench-Lite
file localization, MRR@10: graphify 0.3765, codegraph 0.3158, KYC 0.2137).
Efficiency is not the problem: KYC wins the artifact (729,088 B vs 773,363 and
905,445), ingest wall, query p50 and ingest RSS.

The full level chain (L1 → L6, one document per level, each linked to the next): [`docs/levels/README.md`](docs/levels/README.md). All documents: [`docs/INDEX.md`](docs/INDEX.md).

The full breakdown — scores, the two critical blockers, the smaller defects, and
the TODO tree — lives in [`docs/l1/l1-00-index.md`](docs/l1/l1-00-index.md).
Start there; every number in it is reproducible from
[`docs/l1/l1-06-evidence.md`](docs/l1/l1-06-evidence.md).

## Corrections

| date | text | corrected to | evidence |
|---|---|---|---|
| 2026-11-28 | "Same input, same bytes, every run … across hash seeds" | deterministic **size, page count and ordered knowledge content**; five provenance tables (timestamps, invocation ids) differ by design, so file bytes are not identical | `docs/frameworks/LEDGER.md` L-012; three distinct kyc store hashes at one size in `docs/research/l1-run10-verification.md` |

Full record: `docs/research/audit-corrections-2026-11-28.md`.

## License

[Apache 2.0](LICENSE). Attribution in [NOTICE](NOTICE).
