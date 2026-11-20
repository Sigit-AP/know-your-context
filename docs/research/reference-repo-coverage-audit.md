# Reference-repo coverage audit

**Scope.** Static audit for finish #1–#2. This distinguishes (a) a repository being read/studied, (b) a repository being installed as an Hermes skill, (c) a repository being passed through a product's ingestion/indexing path, and (d) a repository having an executable acceptance test. These are not interchangeable.

**Audit date:** 2026-11-20 UTC. **Product repo:** `/root/know-your-context`, HEAD `bfc9cc1`.

## Executive result

The five requested reference repositories were studied, but the evidence currently available does **not** show that all five were ingested by know-your-context or covered by an end-to-end acceptance test. The three products were installed and exercised, and the three-product stress corpus was ingested by all three products; that corpus was synthetic or a broad `/root/src`/system union, not five individually identified reference-repo runs.

The strongest evidence is therefore:

- **Studied:** all five requested references, according to `skill-repos-study.md`.
- **Installed/loaded as skills:** the local Hermes copies of pm-skills, superpowers, and mattpocock skills.
- **Local source checkout available for static counting:** pm-skills, superpowers, mattpocock/skills, graphify, and codegraph.
- **Not locally available at the paths recorded by the study:** the karpathy-skills clone and TokenEconomizer clone under `~/.hermes/cache/scratch/learn-repos/`.
- **Products actually tested:** Graphify 0.9.111, CodeGraph 1.6.2, and know-your-context 0.3.0. Their install, CLI, and stress-test evidence is in `install-3-products.md` and `stress-3-products.md`.
- **Missing proof:** a per-reference `ingest -> status/counts -> retrieval -> deterministic re-run` acceptance record for each of the five references.

## The five reference repositories: what the evidence proves

| Requested reference | Evidence path used by the study | Static count command result | What was actually done | Coverage verdict |
|---|---|---:|---|---|
| TokenEconomizer (Microsoft) | `/root/.hermes/cache/scratch/learn-repos/TokenEconomizer/` in the study | Path absent at audit time; no fresh count possible | Studied in the earlier research; study reports 17,777 LOC, 282 files, and 48 test files | **Studied only in this audit; ingestion/test not proven** |
| superpowers (obra) | `/root/src/superpowers` and installed `/root/.hermes/skills/superpowers` | Source: 238 files; 120 Markdown / 33,884 lines; 2 TypeScript / 279 lines. Installed: 78 files; 64 Markdown / 9,274 lines; 1 TypeScript / 158 lines | Studied; installed Hermes copy exists; product documentation says superpowers patterns were used in process/wave work | **Studied/installed; reference-repo ingestion not proven** |
| mattpocock/skills | `/root/src/skills` and installed `/root/.hermes/skills/mattpocock-engineering` plus `mattpocock-in-progress` | Source: 190 files; 132 Markdown / 7,795 lines; 0 TypeScript. Installed copies: 60 + 15 files; 38 + 7 Markdown files | Studied; installed Hermes copies exist; product documentation cites selected methods | **Studied/installed; reference-repo ingestion not proven** |
| pm-skills (phuryn) | `/root/src/pm-skills` and installed `/root/.hermes/skills/productivity/pm` | Source: 161 files; 128 Markdown / 12,417 lines; 0 TypeScript. Installed: 72 Markdown files / 6,886 lines | Studied; installed Hermes copy exists; product documentation records planning influence | **Studied/installed; reference-repo ingestion not proven** |
| karpathy-skills (`multica-ai/andrej-karpathy-skills`) | `/root/.hermes/cache/scratch/learn-repos/karpathy-skills/` in the study | Path absent at audit time; no fresh count possible | Studied in the earlier research; study reports 36 files and one SKILL.md | **Studied only in this audit; ingestion/test not proven** |

The earlier study's own boundary is important: it reports **10/10 question scores**, but explicitly says those scores mean that ten selected questions had file/line evidence; they do not mean every file was read or ingested. For example, it records that only selected superpowers and mattpocock skills were read fully, and that most pm-skills content was inspected through frontmatter/patterns.

## File-type blind spots

Counts below come from this audit command (dependency/build directories excluded):

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
from collections import Counter
roots = {
 'pm-skills-source':'/root/src/pm-skills',
 'superpowers-source':'/root/src/superpowers',
 'mattpocock-source':'/root/src/skills',
 'pm-skills-installed':'/root/.hermes/skills/productivity/pm',
 'superpowers-installed':'/root/.hermes/skills/superpowers',
 'mattpocock-installed':'/root/.hermes/skills/mattpocock-engineering',
 'mattpocock-progress':'/root/.hermes/skills/mattpocock-in-progress',
 'graphify-source':'/root/src/graphify',
 'codegraph-source':'/root/src/codegraph',
 'know-your-context':'/root/know-your-context',
}
skip={'.git','node_modules','dist','build','.venv','venv','__pycache__','.next','target'}
for name, root in roots.items():
    files=[p for p in Path(root).rglob('*')
           if p.is_file() and not any(x in p.parts for x in skip)]
    c=Counter(p.suffix.lower() or '<none>' for p in files)
    print(name, len(files), dict(c))
    for ext in ('.md','.py','.ts','.tsx','.js','.json'):
        xs=[p for p in files if p.suffix.lower()==ext]
        print(ext, len(xs), sum(sum(1 for _ in p.open(errors='replace')) for p in xs))
PY
```

Relevant output:

```text
pm-skills-source       files 161   .md 128/12417 lines   .ts 0/0
superpowers-source     files 238   .md 120/33884 lines   .ts 2/279
mattpocock-source      files 190   .md 132/7795  lines   .ts 0/0
pm-skills-installed    files 72    .md 72/6886   lines   .ts 0/0
superpowers-installed  files 78    .md 64/9274    lines   .ts 1/158
mattpocock-installed   files 60    .md 38/2736    lines   .ts 0/0
mattpocock-progress     files 15    .md 7/422      lines   .ts 0/0
graphify-source         files 1068  .md 368/78964  .ts 9/693
codegraph-source        files 1694  .md 97/31294   .ts 1177/418033
know-your-context       files 3822  .md 356/37631  .ts 18/274
```

### Interpretation

1. **Markdown is not executable-code coverage.** The five reference repos are predominantly Markdown skill/process material. A code-only ingestion or LOC report can understate the material that was actually studied. The repository's own inspection guidance notes that pygount classifies Markdown as comments, not code. Acceptance must therefore assert document nodes/sections/content, not only symbol counts.
2. **TypeScript is a real blind spot for product ingestion.** CodeGraph is predominantly TypeScript (1,177 files / 418,033 lines in the static count), while Graphify and know-your-context have only small TypeScript populations in these trees. A successful Python-only fixture cannot establish TypeScript coverage. The acceptance test below requires a TypeScript symbol and a Markdown heading to survive ingestion.
3. **Installed skill trees are not the upstream repositories.** Installed counts are smaller/different from source-checkout counts (for example, source superpowers has 120 Markdown files versus 64 in the installed copy). Treating installed skills as proof that the complete upstream repo was ingested would overclaim coverage.
4. **Generated/vendor/build files must be reported separately.** CodeGraph contains `dist/` and other generated/runtime assets; the count above excludes common build/dependency directories. Product index counts must record the selected root and exclusion policy, otherwise two runs are not comparable.
5. **The product tree itself contains many non-source artifacts.** The know-your-context count includes 874 JSON files, 369 PNGs, 19 ZIPs, and 928 extensionless files. A recursive ingest of the repository is not equivalent to a clean source-only reference-repo ingest.

## Three products: installed/tested versus studied

| Product | Installation evidence | Ingestion/test evidence | What was not tested |
|---|---|---|---|
| Graphify 0.9.111 | `uv tool install 'graphifyy[mcp]'`; `graphify --version` exit 0; graph build, query, and MCP initialize/tools-list handshake | Real graph build and query; stress corpus L1–L4 ingested; stress report records all ingest runs exit 0, with 100 / 1,000 / 5,000 / 5,137 files | Persistent MCP/server query mode was explicitly excluded from stress measurements |
| CodeGraph 1.6.2 | Official `install.sh`; `codegraph --version`, `--help`, `init`, `status`, and query exit 0 | Real indexing/query; stress corpus L1–L4 indexed; stress report records all ingest runs exit 0 | Daemon/server mode was explicitly excluded from stress measurements |
| know-your-context 0.3.0 | `uv sync --frozen`; CLI help; write/read-back/health on a scratch store | Real write/read/health; stress corpus L1–L4 ingested; stress report records all ingest runs exit 0 | The stress run exposed that ordinary `ingest` populates code index but not knowledge nodes, so semantic `query` was not validated by reference-repo ingestion |

The stress report provides actual counts for the shared stress corpus (for example, L4 has 5,137 files and 2,117,598 LOC; know-your-context reports 181,845 symbols and 191,373 code-intel edges in its product index). Those are **product/corpus measurements**, not counts proving that any one of the five requested reference repositories was ingested.

## Practical acceptance test for finish #2

Run the same test independently for each of the five references. Use a pristine copy of the reference root, a new scratch SQLite store, and a manifest recording commit/archive hash, root path, exclusions, file count, byte count, and command exit codes. Do not accept a study note, installed skill count, or `--help` output as a pass.

### Required fixture content

The test corpus must include, in the selected reference root or a tiny sidecar fixture committed with the test:

- at least one Markdown document with a unique heading and a distinctive phrase;
- at least one TypeScript file with a unique exported function/class (use a sidecar only for references that genuinely contain no TypeScript, and mark that fact);
- one source file in the reference's dominant language;
- one cross-file reference/import if the product claims reference resolution.

### Per-repo pass/fail contract

A reference passes only if all checks below are recorded with fresh command output:

1. **Manifest:** the exact reference root is named, its file/byte/hash manifest is saved, and exclusions are explicit. `file_count > 0`; no dependency/build directory is silently included.
2. **Ingest:** the product's documented ingest command exits 0 and reports the same file set on two runs. A non-zero exit, silent truncation, or default file cap is a fail. For know-your-context, pass `--max-files` above the manifest count and assert `guards_hit` does not contain `max_files`.
3. **Count reconciliation:** post-ingest status/database counts are captured. `files_indexed == manifest_files_selected`; the selected Markdown and TypeScript files are present. Any skipped/failed/deleted counts are explained, not ignored.
4. **Markdown retrieval:** a documented read/query command returns the unique heading and distinctive phrase, or a direct document-node/status assertion proves both were stored. Code-symbol counts alone do not pass.
5. **TypeScript retrieval:** the documented code query returns the unique exported symbol with its file path. If the reference has no TypeScript and a sidecar was used, the result must identify the sidecar and the report must say native TypeScript coverage is not demonstrated.
6. **Cross-file behavior:** the imported/called target is present and the expected relationship is returned, if the product advertises relationships. Otherwise record `not supported`, not `pass`.
7. **Determinism:** delete the store, ingest the same bytes again, and compare canonical sorted output (or a documented equivalent). The two manifests, file counts, symbol/document counts, and retrieval payloads must match.
8. **Negative control:** query a deliberately absent phrase/symbol and require a typed no-match/empty result, not a false positive.
9. **Fresh verification:** save command, stdout/stderr, exit code, product version, and timestamp for every check. A report must not claim “tested” from source inspection alone.

### Acceptance matrix for the five references

| Reference | Minimum passing evidence for finish #2 |
|---|---|
| TokenEconomizer | Recreate/obtain the exact study snapshot; ingest its Python package, Markdown docs, and tests; reconcile all selected files; retrieve a unique lifecycle symbol and a unique Markdown heading; run deterministic second ingest. Until the clone is restored, status is **blocked/not proven**, not pass. |
| superpowers | Ingest the selected source checkout (not only installed skills); retrieve a unique skill heading plus a TypeScript sidecar/native symbol; verify one cross-reference or explicitly mark unsupported; deterministic rerun. |
| mattpocock/skills | Ingest `/root/src/skills` with its Markdown/YAML plugin material; retrieve a unique `ask-matt` heading and a source/config symbol; deterministic rerun. The installed Hermes copies are insufficient by themselves. |
| pm-skills | Ingest `/root/src/pm-skills` (or a hash-pinned upstream snapshot); retrieve a unique `create-prd` heading and a second category document; reconcile Markdown counts; TypeScript is absent natively, so use and label a sidecar only if TypeScript coverage is required. |
| karpathy-skills | Recreate/obtain the exact `andrej-karpathy-skills` snapshot; retrieve the unique `karpathy-guidelines` heading and one example phrase; deterministic rerun. Until the clone is restored, status is **blocked/not proven**, not pass. |

## Conclusions and remaining gaps

- The previous research is valuable evidence of **study**, selected reading, and product stress testing, but it does not establish five complete reference-repo ingestion runs.
- Markdown coverage must be measured as document ingestion/retrieval, not inferred from code LOC.
- TypeScript coverage must be tested explicitly; CodeGraph's source tree demonstrates why Python-only tests are insufficient.
- Finish #2 should not claim all five references are “covered” until the matrix above has five fresh pass records. The two missing snapshots (TokenEconomizer and karpathy-skills) are a concrete blocker to a fully reproducible audit.
