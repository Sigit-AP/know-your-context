# L1 Query Manifest Rationale — wave6 draft (gate G7)

Manifest: `.superpowers/finish-loop/wave6/l1-query-manifest-draft.json`
Corpus: `.superpowers/finish-loop/wave5/corpus-L1/L1/` (100 files, 7 sources, seed 7)
Corpus tree digest: `225a9f7a9b0a494f73c3fae795b70b97fb1b6d9cee4fb035129d96ea04719dc0`
(from `.superpowers/finish-loop/wave5/l1-verification.json` — full 64-hex digest, not truncated)
Contract: `bench/competitive/quality/contract.py::load_manifest()` — **validated, exit 0**.

## Split satisfaction

- **10 queries total**: 6 W1 + 4 W2 (plan `docs/plans/finish-1-performance-hardware.md:45`).
- **W1 (exact callers/traversal)**: 2× exact_symbol, 1× caller, 1× callee, 1× cross_file, 1× ambiguous
  (the ambiguous query is a W1 exact-symbol lookup with three equally-valid definitions —
  `main` — which is the honest W1 ambiguity case for this corpus).
- **W2 (text/knowledge)**: 2× text, 1× negative, 1× non_ascii.
- **3 solo W1 probes**: flagged subset of the W1 six via `solo_probe: true` and listed in
  `workload.solo_w1_probes`: `q-l1-w1-exact-scenario`, `q-l1-w1-caller-run-scenario`,
  `q-l1-w1-crossfile-agentic-conversation`. The plan (`:45`, `:67` `solo W1 p50`) treats solo
  probes as the same W1 queries run alone at concurrency 1 for the `solo_w1_ms` metric, not as
  additional queries; the flag form was chosen because `contract.py` defines no separate probes
  array and ignores extra keys.

## Corpus-composition constraint (from finish2-gate-ruling.md A3)

The admitted L1 prefix is documentation-heavy: 41 `.md`, 22 `.yml`, 16 extensionless, 14 `.json`,
**4 `.py`** (all `headroom/benchmarks/*.py`), 0 `.ts`. Every W1 symbol target below therefore lives
in those four Python files — that is the *entire* shared resolvable symbol surface of the corpus.
This is recorded here as a corpus-composition fact, not worked around.

## Per-query rationale

### W1 — exact callers / traversal

**q-l1-w1-exact-scenario** — intent `exact_symbol`, W1, **solo probe**.
Query: `Scenario`. Expected: `relevant`, `file:headroom/benchmarks/bench_latency.py::Scenario`.
Evidence: `bench_latency.py:109-117` — `@dataclass class Scenario:` with fields
`name/content_type/size_label/messages/model_limit`. Verified: `grep "class Scenario"` over all 4
corpus `.py` files returns exactly one hit. Chosen as a solo probe because it is the simplest
possible W1 cell (single definition, single file) — a clean baseline for `solo_w1_p50`.

**q-l1-w1-exact-latency-result** — intent `exact_symbol`, W1.
Query: `LatencyResult`. Expected: `relevant`, `file:headroom/benchmarks/bench_latency.py::LatencyResult`.
Evidence: `bench_latency.py:139-153` — `@dataclass class LatencyResult:`. Sole definition in the
corpus. Second exact-symbol cell; same-file pair with q-l1-w1-exact-scenario tests that a product
distinguishes sibling symbols in one file.

**q-l1-w1-caller-run-scenario** — intent `caller`, W1, **solo probe**.
Query: `run_scenario`. Expected: `relevant`, `file:headroom/benchmarks/bench_latency.py::run_all`.
Evidence: `bench_latency.py:782` — `result = run_scenario(pipeline, scenario, iterations=iterations,
warmup=warmup)` inside `def run_all` (line 758). `grep run_scenario` over the corpus: only the def
(line 697), its docstring, and this one call site. Unique caller → deterministic caller cell.

**q-l1-w1-callee-run-all** — intent `callee`, W1.
Query: `run_all`. Expected: `relevant`,
`file:headroom/benchmarks/bench_latency.py::run_scenario` and
`file:headroom/benchmarks/bench_latency.py::ProfilingPipeline`.
Evidence: `bench_latency.py:758-792` — line 775 `pipeline = ProfilingPipeline()`, line 782 calls
`run_scenario(...)`. These are the two corpus-resident symbols `run_all` invokes
(`ProfilingPipeline.apply` and `TransformTiming` are attribute accesses / imported names; the two
answer IDs are the def-site symbols). This is the traversal counterpart of the caller query.

**q-l1-w1-crossfile-agentic-conversation** — intent `cross_file`, W1, **solo probe**.
Query: `generate_agentic_conversation`. Expected: `relevant`, four answer IDs:
- `file:headroom/benchmarks/__init__.py::generate_agentic_conversation` (re-export, `__init__.py:26`, `:43` `__all__`)
- `file:headroom/benchmarks/bench_latency.py::generate_scenarios` (call at `:586`)
- `file:headroom/benchmarks/agent_cost_benchmark.py::benchmark_coding_agent_explosion` (call at `:187`)
- `file:headroom/benchmarks/agent_cost_benchmark.py::benchmark_conversation_scaling` (call at `:483`)

The defining module (`benchmarks/scenarios/conversations.py`) is **not** in the corpus — the
traversal answer is exactly the set of corpus-resident reference sites, spanning three files.
This is the strongest cross-file cell the corpus honestly supports.

**q-l1-w1-ambiguous-main** — intent `ambiguous`, W1.
Query: `main`. Expected: `ambiguous`, three answer IDs:
`file:headroom/benchmarks/bench_latency.py::main` (`:1182`),
`file:headroom/benchmarks/agent_cost_benchmark.py::main` (`:841`),
`file:headroom/benchmarks/adversarial_ccr_tests.py::main` (`:1838`).
Evidence: `grep "def main"` over the corpus returns exactly these three definitions. Three
equally-valid exact-symbol hits — the corpus's honest ambiguity case (per `tiny_manifest.json`,
ambiguous expects `answer_ids` listing all valid candidates).

### W2 — text / knowledge

**q-l1-w2-text-do-not-track** — intent `text`, W2.
Query: `DO_NOT_TRACK`. Expected: `relevant`, five files:
`codegraph/TELEMETRY.md` (`:20`, `:36`, `:40`, `:84`), `codegraph/README.md`,
`codegraph/CHANGELOG.md`, `headroom/README.md`, `headroom/SECURITY.md` (`:95`).
Evidence: `grep -rl DO_NOT_TRACK` over the corpus returns exactly these five files. Cross-source
(codegraph + headroom) text cell — a knowledge query no symbol index can shortcut.

**q-l1-w2-text-warm-cache-share** — intent `text`, W2.
Query: `WARM_CACHE_SHARE`. Expected: `relevant`,
`file:headroom/benchmarks/agent_cost_benchmark.py::WARM_CACHE_SHARE`.
Evidence: `agent_cost_benchmark.py:57` `WARM_CACHE_SHARE = 0.95` (documented at `:51-56`),
referenced at `:91,102-103,131,700`. Single-file, single-token text cell; complements the
multi-file DO_NOT_TRACK cell at the other breadth extreme.

**q-l1-w2-negative-nonexistent-symbol** — intent `negative`, W2.
Query: `def tokenize_bpe_merges`. Expected: `not_relevant`, `answer_ids: []`.
Evidence: `grep -rn tokenize_bpe_merges` over all 100 corpus files returns zero hits. Headroom's
tokenizer modules are not in the L1 prefix, so the answer is absent from the corpus by
construction — any returned hit is a false positive. (Per `contract.py:86`, a not_relevant query
scores tn=1 only when the product returns nothing.)

**q-l1-w2-nonascii-cafe** — intent `non_ascii`, W2.
Query: `café`. Expected: `relevant`,
`file:headroom/benchmarks/adversarial_ccr_tests.py::test_unicode_normalization_attack`.
Evidence: `adversarial_ccr_tests.py:1472` `"café" can be encoded as:` and `:1486`
`composed = "café"  # é as single char`, inside `def test_unicode_normalization_attack` (`:1468`).
The same test also builds the decomposed form `cafe\u0301` (`:1487`), so the corpus honestly
exercises composed-form non-ASCII retrieval rather than a token containing only ASCII.

## Grounding verification

- Every `answer_ids` entry was checked programmatically against the on-disk corpus: each
  `file:<path>` exists under `corpus-L1/L1/`, and each `::<symbol>` has a
  `def <symbol>` / `class <symbol>` / `<symbol> =` / `__all__`-style occurrence in that file.
  Result: **ALL GROUNDED** (checker run from `corpus-L1/L1`, exit 0).
- `load_manifest()` run from repo root: **exit 0**; 10 queries; IDs unique; W1=6, W2=4;
  solo probes = the three flagged W1 IDs.
- No query could not be grounded honestly. The corpus's thin symbol surface (4 `.py` files)
  is the limiting fact and is recorded above, per gate-ruling A3 — no answers were fabricated
  to make the W1 cells look richer than the corpus supports.

## Deliberate non-choices

- No callee/caller queries on `smart_crush_tool_output`, `SmartCrusherConfig`,
  `generate_rag_conversation`, etc. as *definitions*: they are imported from headroom modules
  outside the L1 prefix, so a definition-answering query would be ungrounded. They appear only as
  reference sites inside the cross_file query.
- The negative query uses a plausible-but-absent tokenizer symbol rather than a random string, so
  a false positive is meaningful (a product inventing a plausible hit fails the cell).
