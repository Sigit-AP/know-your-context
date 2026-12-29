# Wave 19 — F2 Verify: kyc ingest artifact size on canonical corpus (schema v8)

**Label:** engineering measurement probe, not a competitive result.

## Verdict

- **Gate F2: PASS** — artifact 880,640 B ≤ 1,488,978 B gate, **headroom 608,338 B** (~40.9% under gate).
- Schema v8 confirmed active (MAX(schema_versions.version) = 8; interning tables `paths`, `nodes`, `kinds` all present).
- vs wave12 baseline (1,712,128 B): **−831,488 B (−48.56%)**.

## Command

```
cd /root/.hermes/cache/scratch/wave19-f2/work
/root/know-your-context/.venv/bin/python -m know_your_context \
  --store /root/.hermes/cache/scratch/wave19-f2/work/kyc.sqlite3 \
  ingest-directory input --max-files 1024
```

(`input` was a directory copy of the canonical corpus — see note below.)

## Timestamps & exit

- Start (UTC): 2026-11-25T18:36:42.317Z
- End   (UTC): 2026-11-25T18:36:44.696Z
- Duration: ~2.38 s
- Exit code: 0

## Artifact measurement

- Path: `/root/.hermes/cache/scratch/wave19-f2/work/kyc.sqlite3`
- `stat -c %s` → **880,640 bytes**
- MiB: **0.8398 MiB**

## Schema sanity check

```
SELECT MAX(version) FROM schema_versions;           -- 8
SELECT name FROM sqlite_master WHERE type='table'
  AND name IN ('paths','nodes','kinds');            -- kinds, nodes, paths (all 3 present)
```

Interning tables present: **yes** (proves v8 path/node/kind interning is active, not a stale v7 artifact).

## Gate F2

- Gate: artifact ≤ 1,488,978 B (1.42 MiB)
- Measured: 880,640 B
- **Verdict: PASS**
- Margin (headroom): **+608,338 B** under the gate

## Delta vs wave12 baseline

- Wave12 baseline (pre-v8 code, same canonical corpus): 1,712,128 B
- Wave19 measurement (schema v8): 880,640 B
- Absolute reduction: **831,488 B**
- Percent reduction: **48.56%**

## Corpus

- Path used: `/root/know-your-context/.superpowers/finish-loop/wave8/fanout/kyc` (canonical wave8 fanout corpus, 100 files; harness-method corpus_sha256 8a31fb71c6de8dff58cdd89b4912d97bb98e1a41d4d01e2d75236e7e51964b5a).
- Note: a symlink `input -> <corpus>` was rejected by the ingestor with `PATH_OUTSIDE_ROOT` ("path 'input' escapes the ingestion root"). To stay read-only on the repo, the corpus was **copied** (`cp -r`) into the scratch work dir as `input/` and ingested from there. File count verified at 100 before ingest. The source corpus was not modified.

## Logs

- stdout: `/root/.hermes/cache/scratch/wave19-f2/work/stdout.log`
- stderr: `/root/.hermes/cache/scratch/wave19-f2/work/stderr.log`
- exit/start/end: `/root/.hermes/cache/scratch/wave19-f2/work/{exit,start,end}.txt`
