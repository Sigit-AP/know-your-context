# G9 Ruling: Canonical graphify Version Pin

**Date:** 2026-11-25
**Status:** RESOLVED
**Ruling:** `graphifyy[mcp]==0.9.95` (project venv) is canonical. `/usr/local/bin/graphify` (0.9.91) MUST NOT be used for benchmarking.

## Verdict

The canonical graphify for all know-your-context benchmark runs (G10 freeze, G11 reps, G12 scoring) is:

```
/root/know-your-context/.venv/bin/graphify  →  graphifyy 0.9.95
```

The other binary on the host:

```
/usr/local/bin/graphify  →  symlink to /opt/graphify-venv/bin/graphify  →  graphifyy 0.9.91
```

is a **stale, system-level install** that pre-dates the current project pin and contains known bugs that affect graph construction output.

## Evidence

### 1. Two distinct installations on this host

```
$ which -a graphify
/usr/local/bin/graphify

$ ls -la /usr/local/bin/graphify
/usr/local/bin/graphify -> /opt/graphify-venv/bin/graphify

$ /usr/local/bin/graphify --version
graphify 0.9.91

$ /root/know-your-context/.venv/bin/graphify --version
graphify 0.9.95
```

`/opt/graphify-venv/pyvenv.cfg` shows it was created as a standalone venv (not pipx, not system package). It is **not** referenced by `pyproject.toml`; it is an unrelated environment installed at `/opt/`.

### 2. Project pin is unambiguous and consistent across history

```
$ grep graphify /root/know-your-context/pyproject.toml
    "graphifyy[mcp]==0.9.95",
```

`git log` confirms every recent commit that touched `pyproject.toml` (6cd3168, ea4f07d, d4067b3) pins `0.9.95`. No commit has ever pinned 0.9.91.

### 3. Venv installation is the project's own environment

```
$ /root/know-your-context/.venv/bin/pip show graphifyy
Name: graphifyy
Version: 0.9.95
Location: /root/know-your-context/.venv/lib/python3.14/site-packages
Required-by: know-your-context    ← installed as a dep of THIS project
```

The `/opt/graphify-venv` install has `Required-by:` (empty) — nothing depends on it; it is orphaned.

### 4. Functional differences between 0.9.91 and 0.9.95 are benchmark-material

`diff -rq` on the two `site-packages/graphify/` trees shows **96 differing source files** (excluding `__pycache__`). Inspection of `cli.py` and `build.py` diffs reveals upstream bug fixes that directly alter graph build output:

- **#2879 (cli.py):** Files an extractor "declines by design" (data JSON) now get an `ast_empty: true` manifest marker and are skipped by the zero-node heal. In 0.9.91 these files are re-queued on every incremental build forever — different graph state, different node/edge counts over repeated runs.
- **#4670 (build.py):** Import edges referencing framework-style headers (`#import <Kit/ToolEvent.h>`) are now re-pointed through the alias index to the real file node **before** stub minting. In 0.9.91 the raw build path minted external stubs for files that were in the corpus, leaving import edges on stub nodes — different edge targets, different connectivity, different clustering.
- **Ambiguity refusal (cli.py):** `_is_ambiguity_refusal` is now used in the `query` command path — query output semantics differ.

These are not cosmetic changes. Any benchmark metric derived from graph structure (node count, edge count, connectivity, community detection, query results) will differ between 0.9.91 and 0.9.95 on the same input.

## Impact on Benchmark Reproducibility

- **G10 (freeze):** A freeze taken with 0.9.91 bakes in stub-node artifacts and stale-heal state that 0.9.95 does not produce. Frozen baselines are not comparable across versions.
- **G11 (reps):** Repeated runs under 0.9.91 diverge from 0.9.95 on incremental builds due to the #2879 heal loop.
- **G12 (scoring):** Any scoring rubric that counts edges, stubs, or query behavior is version-sensitive.

Mixing versions across waves invalidates cross-wave comparisons.

## Recommended Invocation Procedure

For **all** benchmark runs from this point forward:

1. **Always invoke via the absolute venv path**, never via PATH:
   ```
   /root/know-your-context/.venv/bin/graphify <args>
   ```
2. **Or** activate the project venv first so `graphify` resolves to the venv:
   ```
   source /root/know-your-context/.venv/bin/activate
   graphify <args>
   ```
3. **Never** rely on bare `graphify` from an unactivated shell — PATH resolves to `/usr/local/bin/graphify` (0.9.91) on this host.
4. Benchmark harnesses and run scripts should assert the version before measurement:
   ```
   test "$(/root/know-your-context/.venv/bin/graphify --version)" = "graphify 0.9.95"
   ```
5. Do **not** modify, uninstall, or symlink-over `/usr/local/bin/graphify` or `/opt/graphify-venv/` — they are outside project scope and may be used by other tooling. Just don't invoke them for benchmarking.

## Verification of Chosen Binary

```
$ /root/know-your-context/.venv/bin/graphify --version
graphify 0.9.95          (exit 0)

$ /root/know-your-context/.venv/bin/graphify --help
Usage: graphify <command>
Commands:
  install [--platform P]  ...
  uninstall               ...
  path "A" "B"            ...
  explain "X"             ...
  diagnose multigraph     ...
  clone <github-url>      ...
  merge-driver ...        ...
  merge-graphs ...        ...
  ...                     (exit 0)

$ /root/know-your-context/.venv/bin/graphify diagnose --help
Run 'graphify --help' for full usage.    (exit 0)
```

Binary launches, reports the pinned version, and enumerates the full command surface without import errors.

## Out of Scope

- No changes made to `pyproject.toml`, system packages, `/usr/local/bin/`, or `/opt/graphify-venv/`.
- No installs or uninstalls performed.
- This ruling only designates the canonical binary; it does not upgrade or downgrade anything.
