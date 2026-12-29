# Graphify Preflight Evidence (read-only)

**Status:** `BELUM TERUKUR` for benchmark readiness. This report records availability and metadata evidence only; it is not a performance, capability, corpus, or parity result.

## Scope and evidence rule

- Repository reviewed: `/root/know-your-context`.
- Existing Wave 1 preflight rules require evidence per independent `LEVEL × PRODUCT` cell: frozen run identity, corpus/query manifests and hashes, current revision, fresh product artifact, exact command/environment, raw stdout/stderr, exit code, workload/error completeness, contamination record, repeated clean runs, and independent verification.
- No benchmark, corpus generation, stress run, or source change was performed for this report.
- Unknown or unsupported-by-evidence items are intentionally recorded as `BELUM TERUKUR`; no corpus or capability support is inferred from CLI help, package imports, plans, or historical reports.

## Verified host executable

The host Graphify executable was checked directly, without PATH discovery or repository substitution:

| Field | Verified value |
|---|---|
| Requested executable path | `/usr/local/bin/graphify` |
| Resolved executable path | `/opt/graphify-venv/bin/graphify` |
| Executable check | regular file and executable: `True` |
| Version command | `/usr/local/bin/graphify --version` |
| Version command exit | `0` |
| Exact version output | `graphify 0.9.91` |
| SHA-256 of `/usr/local/bin/graphify` | `961c5c310041ee237dd9bd33fbac475a3061cc5b7724427ef3fb950baac8dee6` |

The host executable's help command was also verified:

```text
/usr/local/bin/graphify --help
exit=0
```

The output lists Graphify commands including `query`, `path`, `explain`, `god-nodes`, `update`, `cluster-only`, `extract`, `benchmark`, and export commands. Listing a command proves only that the installed CLI advertises it; execution on the target corpus and benchmark interface is `BELUM TERUKUR`.

## Repository separation and venv distinction

The host Graphify installation and any Graphify repository remain separate from this repository. The preflight evidence must not silently replace the host executable with `/root/src/graphify` or with the repository's dependency.

The following were separately observed:

| Check | Result |
|---|---|
| `/root/src/graphify` Git HEAD | `10130e79ed9caf8f60d998073e097531eaa1a395` |
| Repo venv package metadata (`graphifyy`) | `0.9.95` |
| Repo venv import location | `/root/know-your-context/.venv/lib/python3.14/site-packages/graphify/__init__.py` |
| Repo venv import probe | exit `0` for `import graphify, graphify.build, graphify.validate` |

These are different evidence objects. The repo venv's `graphifyy==0.9.95` and `/root/src/graphify` checkout must not be reported as the host executable `graphify 0.9.91`, and neither supplies benchmark evidence for the other.

## Exact commands verified

The following commands were run read-only with the absolute project interpreter where applicable:

```bash
/usr/local/bin/graphify --version
/usr/local/bin/graphify --help
/root/know-your-context/.venv/bin/python -c "from pathlib import Path; p=Path('/usr/local/bin/graphify'); print(p.resolve()); print('executable=',p.is_file() and __import__('os').access(p,__import__('os').X_OK))"
/root/know-your-context/.venv/bin/python -c "import importlib.metadata as m; print(m.version('graphifyy'))"
/root/know-your-context/.venv/bin/python -c "import graphify, graphify.build, graphify.validate; print(graphify.__file__)"
test -d /root/src/graphify && git -C /root/src/graphify rev-parse HEAD || true
sha256sum /usr/local/bin/graphify
/root/know-your-context/.venv/bin/pytest /root/know-your-context/tests/competitive/test_preflight_graphify.py -q
```

The preflight unit test result was:

```text
3 passed in 0.70s
exit=0
```

That test uses temporary fake executables and missing paths to verify that the preflight adapter records commands, exit codes, and missing metadata honestly. It does not test Graphify corpus support or benchmark readiness.

## What the preflight adapter actually proves

`bench/competitive/preflight/graphify.py` was reviewed. Its behavior is limited to:

1. Verify an explicitly supplied executable path is a real executable file.
2. Run `<executable> --version` with a 10-second metadata timeout and retain argv, stdout, stderr, and exit code.
3. Run `<executable> --help` with the same metadata-only behavior.
4. If an explicitly supplied repository path is a verified Git worktree, run `git -C <repo> rev-parse HEAD` and retain its result.
5. Return missing/failed metadata as `None` or a named reason rather than inventing values.

It intentionally treats `executable` as a path, not a command name: it does not search PATH or guess an installation. It never runs `extract`, `update`, `query`, `benchmark`, MCP, a corpus build, or a stress workload.

## Benchmark-readiness status

Availability is not benchmark readiness. A successful version/help probe establishes only that one executable is present and responds to metadata commands. It does **not** establish that Graphify can execute a comparable benchmark workload, produce the required artifact, or support any claimed capability.

| Required benchmark evidence | Status | Reason |
|---|---|---|
| Frozen run ID and immutable manifest | `BELUM TERUKUR` | No fresh benchmark run was created. |
| Current KYC HEAD/dirty state bound to a run | `BELUM TERUKUR` | No benchmark window was frozen. |
| Frozen corpus bytes, per-file hashes, aggregate hash | `BELUM TERUKUR` | No corpus was selected or measured here. |
| Frozen query manifest and denominator | `BELUM TERUKUR` | No benchmark queries were executed here. |
| Fresh Graphify graph/store built from that corpus | `BELUM TERUKUR` | No product build was run here. |
| Graphify artifact size/hash and provenance | `BELUM TERUKUR` | No benchmark artifact exists from this review. |
| Exact benchmark argv/environment/timeout/mode | `BELUM TERUKUR` | Metadata argv is not a benchmark workload. |
| Complete workload, error, timeout, SIGKILL, and exit semantics | `BELUM TERUKUR` | No workload ran. |
| Serial-window and contamination record | `BELUM TERUKUR` | No measurement window ran. |
| Three distinct clean repetitions and median/band | `BELUM TERUKUR` | No scored metric was repeated. |
| Independent verifier decision over raw artifacts | `BELUM TERUKUR` | No benchmark raw artifacts exist. |
| Corpus parity with KYC or CodeGraph | `BELUM TERUKUR` | No shared corpus run was performed. |
| Query/retrieval quality, relevance, or accuracy | `BELUM TERUKUR` | CLI availability and hit/no-hit behavior cannot prove these. |
| Daemon/server/MCP parity for a selected benchmark mode | `BELUM TERUKUR` | No mode was registered or exercised. |
| L1–L6 capability support | `BELUM TERUKUR` | No level-specific workload or scale contract was measured. |

Historical documents contain Graphify runs and claims, but they are not silently promoted to current preflight evidence: they use other run identities, corpus/store states, and in places other Graphify versions (for example, the W9 document records `0.9.95`, while the verified host executable here is `0.9.91`). A historical row may be useful as a lead for reproduction, not as current proof.

## Conclusion

**Graphify is available as `/usr/local/bin/graphify` at verified version `0.9.91`, and its metadata probes exit 0. Benchmark readiness is `BELUM TERUKUR`.** No corpus support, level support, comparable performance, quality, MCP/server parity, or capability coverage is admitted until a fresh frozen run supplies the required raw evidence and independent verification.
