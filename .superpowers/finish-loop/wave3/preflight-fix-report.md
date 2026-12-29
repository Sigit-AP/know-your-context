# Wave 3 — Bench preflight repair (CodeGraph asset path + executable resolution)

Run: 2026-11-25, HEAD `4064f32e9e79abe3ca0e9195f4373511894faf60` (worktree already dirty
from earlier waves; nothing was committed, reset, stashed or cleaned).
Scope: **preflight / metadata only.** No corpus was materialized, indexed or queried; no
benchmark number was produced by this work.

## 1. Defects, as reproduced before any edit

### Defect 1 — CodeGraph runtime schema was looked up at the wrong path

```
$ .venv/bin/python -c 'from bench.competitive.preflight.codegraph import preflight; ...'
{
  "status": "MISSING",
  "path": "/root/src/codegraph",
  "version": null,
  "package_version": "1.6.2",
  "executable": "/root/src/codegraph/dist/bin/codegraph.js",
  "assets": ["/root/src/codegraph/dist/extraction/wasm"],
  "checks": ["/root/src/codegraph/dist/schema.sql"],
  "reason": "required runtime assets are missing"
}
EXIT=0
```

On disk: `dist/schema.sql` **absent**, `dist/db/schema.sql` **present (11.4K)**,
`dist/extraction/wasm/` present. The adapter required a file CodeGraph 1.6.2 does not ship,
so a complete checkout was reported MISSING.

### Defect 2 — both products are absolute-path-only, but resolution only used `PATH`

```
$ .venv/bin/python -m bench.competitive.preflight.kyc --root . --require-command know-your-context
status: REFUSED
refusal: {"code": "MISSING_REQUIRED_COMMAND", "message": "Refusing preflight: a required command is unavailable.", "missing": ["know-your-context"]}
commands: {"know-your-context": {"available": false, "path": null, "version": null}}
EXIT=2
```

Yet both products run fine when addressed directly:

```
$ /root/know-your-context/.venv/bin/know-your-context --version       -> know-your-context 0.3.0   EXIT=0
$ /root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph --version -> 1.6.2                EXIT=0
$ which codegraph know-your-context                                   -> (nothing)                  EXIT=1
```

`kyc.py:61` and `codegraph.py:108` both called `shutil.which`, which can only see `PATH`.
Both preflights therefore refused a working install.

## 2. Node-runtime finding (measured, not assumed)

| runtime | version | how observed |
| --- | --- | --- |
| host `node` (on `PATH`) | `v26.12.1` | `node --version`, EXIT=0 |
| CodeGraph bundled node | `v24.16.0` | `<bundle>/node --version`, EXIT=0 |
| CodeGraph `engines.node` | `>=20.0.0 <25.0.0` | `package.json` |
| checkout entry `dist/bin/codegraph.js version` (shebang → host node) | refused | EXIT=1 |
| npm shim `node_modules/.bin/codegraph version` | `1.6.2` | EXIT=0 |

The checkout entry point under the host runtime refuses to start:

```
$ /root/src/codegraph/dist/bin/codegraph.js version
[CodeGraph] Unsupported Node.js version: 26.12.1
... Node.js 25.x has a V8 WASM JIT (turboshaft) Zone allocator bug ...
EXIT=1
```

So the npm thin-installer shim is the **correct** entry point on this host: it execs the
bundle's own Node 24. The fix therefore ranks the shim **above** the checkout's own `bin`
entry. Nothing here asserts that CodeGraph is compatible with Node 26 — the opposite was
observed. `preflight()` now records `host_node` and `runtime_node`, each obtained by
actually running `--version`; when the layout is not recognisable `runtime_node` is `None`
rather than a guess.

## 3. Diff summary

Three files touched (plus the wave3 artifacts). No file outside
`bench/competitive/preflight/{codegraph,kyc}.py`, the one new test file and
`.superpowers/finish-loop/wave3/` was modified.

### `bench/competitive/preflight/codegraph.py` (267 → 501 lines)

- New constants: `COMMAND`, `ENV_OVERRIDE = "CODEGRAPH_BIN"`, `NPM_BUNDLE_BIN`,
  `CANONICAL_SCHEMA = dist/db/schema.sql`, `LEGACY_SCHEMA = dist/schema.sql`, `WASM_ASSET`.
- New `Candidate` and `Resolution` dataclasses; `PreflightResult` gained
  `resolution`, `executable_source`, `schema_path`, `schema_source`, `host_node`,
  `runtime_node` (all defaulted, so positional construction stays source-compatible).
- `_executable()` (PATH-only, `shutil.which`) **replaced** by `_candidate_fault()` /
  `_resolve_executable()`, which evaluates the whole ordered candidate list and records,
  per candidate, `source`, `path`, `selected` and the reason it lost
  (`argument` → `env:CODEGRAPH_BIN` → `path` → `venv` → `npm-bundle` → `package-bin`).
- `_schema()` accepts the canonical path first and the legacy path second, returning which
  one supplied the file; both are named in the failure reason when neither exists.
- `preflight(..., environ=None)` added so callers/tests can pin `PATH` and the overrides
  without mutating process state.

### `bench/competitive/preflight/kyc.py` (164 → 332 lines)

- New constants: `PRODUCT_COMMAND`, `ENV_OVERRIDES = {"know-your-context": "KYC_BIN"}`,
  `NPM_BUNDLE_BIN`, `COMPANION_COMMANDS`.
- `_command_capability()` **replaced** by `_resolve_command()` + `_command_capability()`;
  each command record now carries `source`, `exit_code`, `reason` and the full
  `resolution` list (argument → env → `path` → `venv` → `npm-bundle`).
- `probe()` accepts `command_overrides` and `environ`; the CLI gained
  `--command-path NAME=PATH`.

### `tests/competitive/test_preflight_resolution.py` (new, 326 lines, 16 tests)

Fixture-only — builds fake executables and fake CodeGraph checkouts under `tmp_path` and
controls `PATH` through the injected `environ` mapping, so no test needs the real venv or
the real npm bundle to exist.

## 4. TDD — RED then GREEN

RED, immediately after writing the tests against the unmodified modules:

```
$ .venv/bin/python -m pytest tests/competitive/test_preflight_resolution.py -q
E   AttributeError: module 'bench.competitive.preflight.codegraph' has no attribute 'NPM_BUNDLE_BIN'
16 failed in 0.98s
EXIT=1
```

GREEN, after the implementation:

```
$ .venv/bin/python -m pytest tests/competitive/test_preflight_resolution.py -q
16 passed in 0.50s
EXIT=0
```

Coverage map (test → requirement):

| requirement | test |
| --- | --- |
| explicit argument override wins | `test_explicit_argument_override_wins_over_path_and_bundle` |
| env override wins when no argument | `test_env_override_used_when_argument_absent` |
| PATH fallback | `test_path_fallback_used_when_no_override` |
| npm-bundle fallback | `test_npm_bundle_fallback_when_not_on_path` |
| venv console-script fallback | `test_kyc_venv_console_script_fallback` |
| KYC env override + companion npm bundle | `test_kyc_env_override_and_npm_bundle_candidates` |
| KYC per-command argument override | `test_kyc_command_override_argument_wins` |
| absolute path accepted while absent from PATH (the exact regression) | `test_absolute_override_accepted_although_not_on_path` |
| unusable override fails closed, no silent fallback | `test_unusable_override_fails_closed_instead_of_silently_falling_back` |
| non-executable override is UNAVAILABLE, not ready | `test_non_executable_override_is_unavailable_not_ready` |
| no CodeGraph candidate → MISSING (not READY) | `test_no_codegraph_candidate_is_missing_not_ready` |
| no KYC candidate → REFUSED (not READY) | `test_no_kyc_candidate_is_refused_not_ready` |
| legacy-only schema accepted and reported | `test_legacy_schema_only_is_accepted_and_reported` |
| canonical schema preferred and reported | `test_canonical_schema_is_preferred_and_reported` |
| neither schema path → MISSING, both paths named | `test_missing_both_schema_paths_names_both` |
| missing wasm asset still MISSING | `test_missing_wasm_asset_stays_missing` |

## 5. After — both preflights against the real installed products

```
$ .venv/bin/python -c 'from bench.competitive.preflight.codegraph import preflight; ...'
status: READY | version: 1.6.2
executable: /root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph | source: npm-bundle
schema: /root/src/codegraph/dist/db/schema.sql canonical
assets: [dist/db/schema.sql, dist/extraction/wasm]
host_node: v26.12.1 | runtime_node: v24.16.0
caps: [('init','AVAILABLE',0), ('query','AVAILABLE',0)]
EXIT=0
```

```
$ .venv/bin/python -m bench.competitive.preflight.kyc --root . \
    --require-command know-your-context --require-command codegraph
EXIT=0
status: READY | refusal: None
  know-your-context  available=True  source=venv        path=/root/know-your-context/.venv/bin/know-your-context  version=know-your-context 0.3.0
  codegraph          available=True  source=npm-bundle  path=/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph  version=1.6.2
```

```
$ .venv/bin/python -c 'from bench.competitive.preflight.graphify import preflight_graphify; ...'
available: True | version: graphify 0.9.95 | commit: 10130e79ed9caf8f60d998073e097531eaa1a395
EXIT=0
```

Machine-readable: `.superpowers/finish-loop/wave3/preflight-after.json`
(`wave3.preflight.after.v1`, three product records, `benchmark_executed: false`).

### Before → after

| product | before | after | resolution path used | probe exit |
| --- | --- | --- | --- | --- |
| KYC | `REFUSED` / `MISSING_REQUIRED_COMMAND` | `READY` | venv console script (`.venv/bin/know-your-context`) | 0 |
| CodeGraph | `MISSING` / `required runtime assets are missing` | `READY` | npm shim (`node_modules/.bin/codegraph` → bundled Node 24) | 0 |
| Graphify | `READY` (module untouched, absolute path supplied) | `READY` | explicit absolute path (`.venv/bin/graphify`) | 0 |

## 6. Fail-closed behaviour — re-proved after the change

Deliberately adversarial runs, each asserting the new resolver cannot manufacture a pass:

| scenario | result |
| --- | --- |
| `executable="/nonexistent/codegraph"` | `MISSING`, `executable=None`, reason `explicit argument override … path does not exist` |
| `CODEGRAPH_BIN` = a non-executable file | `UNAVAILABLE`, `executable=None`, reason `exists but is not executable` — no silent fallback to a lower candidate |
| PATH emptied, npm shim hidden, checkout has no `bin`, no venv script | `MISSING`, reason names all four rejected candidates |
| KYC, PATH emptied, no venv, no companion bundle | `REFUSED` / `MISSING_REQUIRED_COMMAND`, `path=None` |
| KYC, `KYC_BIN="/nonexistent/kyc"` | `REFUSED` / `MISSING_REQUIRED_COMMAND`, `path=None` |
| PATH emptied, shim hidden, checkout entry present | falls through to `package-bin`, then fails the version probe under host Node 26.12.1 → `UNAVAILABLE`, **not** READY |

The last row is the important one: even when resolution succeeds, the version probe still
has veto power, and the host runtime is genuinely incompatible — so the shim ranking is not
cosmetic.

## 7. Commands with exit codes

| # | command | exit |
| --- | --- | --- |
| 1 | `.venv/bin/python -m pytest tests/competitive/test_preflight_resolution.py -q` (RED, pre-fix) | 1 (16 failed) |
| 2 | `.venv/bin/python -m pytest tests/competitive/test_preflight_resolution.py -q` (GREEN) | 0 (16 passed) |
| 3 | `.venv/bin/python -m pytest tests/competitive/test_preflight_codegraph.py tests/competitive/test_preflight_kyc.py tests/competitive/test_preflight_graphify.py tests/competitive/test_preflight_resolution.py -q` | 0 (28 passed) |
| 4 | `.venv/bin/python -m ruff check bench/competitive/preflight/codegraph.py bench/competitive/preflight/kyc.py tests/competitive/test_preflight_resolution.py` | 0 (`All checks passed!`) |
| 5 | `.venv/bin/python -m ruff format --check <same three files>` | 0 (`3 files already formatted`) |
| 6 | `.venv/bin/python -m pyright <same three files>` | 0 (`0 errors, 0 warnings`) |
| 7 | `.venv/bin/python -m bench.competitive.preflight.kyc --root . --require-command know-your-context --require-command codegraph` | 0 (`READY`) |
| 8 | `python -c '... codegraph.preflight()'` (real checkout) | 0 (`READY`, 1.6.2) |
| 9 | `python -c '... preflight_graphify(...)'` (real install, untouched module) | 0 (`available: True`) |
| 10 | `.venv/bin/python /root/.hermes/cache/scratch/record_preflight_after.py` | 0 (artifact written) |

`pytest tests/competitive/ -q` (the whole directory) was **not** used as a gate: it exceeded
a 180 s foreground budget and was abandoned rather than left running. The four preflight
suites are the relevant scope and they pass.

## 8. Residual limitations

1. **L1 corpus is still the blocker, not preflight.** Preflight is now green for all three
   products, but `STATE.md` records that Graphify and CodeGraph per-file eligibility
   records carry no `loc`, which blocks honest L1 materialization. That is the sibling
   track's work (`wave3/graphify-loc.json`, `wave3/codegraph-loc.json`); preflight cannot
   unblock it.
2. **Two hard-coded absolute defaults.** `NPM_BUNDLE_BIN` is a module constant
   (`/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph`). It is correct for
   this host and overridable via `CODEGRAPH_BIN` / `KYC_BIN` / `--command-path`, but a
   different host would need the constant moved to configuration. Deliberate: the task
   required a deterministic candidate list, not a search heuristic.
3. **`runtime_node` is inferred from layout, then verified.** It is reported only when a
   `<node_modules>/@colbymchenry/codegraph-*` bundle with an executable `node` is found next
   to the shim; otherwise it is `None`. A relocated/self-healed bundle under
   `~/.codegraph/bundles/` would report `None`.
4. **Explicit overrides are authoritative, which is a deliberate inversion of some
   resolvers.** A typo in `CODEGRAPH_BIN` fails the preflight instead of quietly using the
   working shim. That is the fail-closed choice; it can surprise a caller who expects
   fallback.
5. **`probe_exit_code` for KYC is the real `--version` exit code, not a synthetic 0.** It
   would be non-zero for a resolved-but-refusing executable, which is the intended signal.
6. **Preflight still cannot detect a semantically wrong schema file.** It checks presence
   and location, not content; `dist/db/schema.sql` is accepted as canonical on the strength
   of CodeGraph's own layout, not on a hash of expected DDL.
7. **No benchmark was run and none of this is a competitive result.** Every command above is
   `--version`, `--help`, `git rev-parse` or a Python import.
