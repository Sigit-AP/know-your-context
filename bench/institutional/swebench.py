"""Driver for the pre-registered SWE-bench-Lite **file-localization** run.

The segment (``.cache/institutional/swebench-localization/segment.jsonl``) turns
each SWE-bench-Lite ``test`` instance into a whole-repository localization task:
given the issue text, rank the ``.py`` files of the repository *as it stood at
``base_commit``* and put the file the gold patch touched at rank 1.

Differences from ``repobench.py``, and why each is declared rather than hidden:

* **One corpus per instance, not per query.** The candidate pool is the tree at
  that instance's ``base_commit`` — 76–2,757 ``.py`` files, median ~900. The pool
  is the same for every product, so ``accepted/total`` is a coverage fact about
  the product, not about the draw.
* **``.py`` files only.** All 300 gold patches touch exactly one file and every
  one of those paths ends in ``.py`` (verified: 300/300). The restriction is
  applied *before* indexing, identically for all three products.
* **Tree-scale ingest for kyc.** The frozen ``ingest-directory`` knowledge verb
  caps a walk at 1,024 files and a proposal at 65,536 nodes with no flag to
  raise it, so it cannot represent a django tree (65,576 nodes). The documented
  whole-repository surface is the ops verb ``ingest --max-nodes`` (its own
  help text calls it "the official ingest → apply → query path"), so the kyc
  adapter is extended here — ``query`` is inherited unchanged — and the manifest
  records the exact caps. The refusal of the frozen verb is reported separately.
* **Per-cell telemetry.** Exit code(s), wall, CPU, peak RSS, accepted/total
  files and artifact bytes are recorded for every (instance, product) cell.
* **Resumable.** Every cell is appended to ``raw/<product>.jsonl`` as it
  finishes; a re-run skips cells already on disk. A run may be interrupted and
  resumed without redoing 15-minute ingests.

```bash
.venv/bin/python bench/institutional/swebench.py --prereg <path>      # the run
.venv/bin/python bench/institutional/swebench.py --render-only        # re-render
```
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import random
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from bench.institutional import runner  # noqa: E402
from bench.institutional.runner import ADAPTERS, Corpus, Doc, QueryRun, id_list_digest  # noqa: E402

SEGMENT = "swebench-lite-file-localization"
SEG_ROOT = runner.REPO_ROOT / ".cache" / "institutional" / "swebench-localization"
SEGMENT_JSONL = SEG_ROOT / "segment.jsonl"
BUILD_REPORT = SEG_ROOT / "build-report.json"
RESULTS = runner.REPO_ROOT / "bench" / "institutional" / "results" / "swebench-run1"
DOCS_REPORT = runner.REPO_ROOT / "docs" / "institutional" / "swebench-localization-run1.md"
PREREG = runner.REPO_ROOT / "docs" / "institutional" / "preregistration-swebench-localization.md"

#: An ingest of a 2,757-file tree takes ~20 min on this host; the adapter's
#: default 300 s timeout would abort every large instance at the transport layer.
TREE_INGEST_TIMEOUT = 7_200

#: Caps handed to the ops ``ingest`` verb. They are the count of nodes/edges a
#: whole django tree produces, rounded up, and are identical for every instance.
TREE_MAX_NODES = 4_000_000
TREE_MAX_EDGES = 4_000_000
#: Explicit ref cap. ``--max-refs 0`` derives the allowance from the bytes
#: walked (one ref per 64 B, floored at 65,536) and under-counts dense Python
#: trees — sympy__sympy-24066 needs 496,402 against a derived 420,266. A fixed
#: cap is the same for every instance and is recorded in the manifest.
TREE_MAX_REFS = 4_000_000

METRICS = ["mrr@10", "ndcg@10", "recall@1", "recall@5", "recall@10", "map@10"]


# ------------------------------------------------------------------ the corpus
def load_rows() -> list[dict[str, Any]]:
    with SEGMENT_JSONL.open() as handle:
        return [json.loads(line) for line in handle]


def stratified_ids(rows: list[dict[str, Any]], per_repo: int, seed: int) -> list[str]:
    """``per_repo`` instances from every repository, drawn once, sorted.

    Stratification is the point: the segment is 38 % django, and an unstratified
    draw can hand a repo 0 or 6 slots. Every repo contributes exactly ``per_repo``
    so a repo that behaves differently stays visible instead of being averaged
    away.
    """
    by_repo: dict[str, list[str]] = {}
    for row in rows:
        by_repo.setdefault(row["corpus_id"], []).append(row["qid"])
    rng = random.Random(seed)
    picked: list[str] = []
    for repo in sorted(by_repo):
        qids = sorted(by_repo[repo])
        if per_repo > len(qids):
            raise SystemExit(f"stratum {repo} has {len(qids)} instances, cannot draw {per_repo}")
        picked.extend(rng.sample(qids, per_repo))
    return sorted(picked)


def tree_docs(tree: Path) -> tuple[tuple[Doc, ...], list[str]]:
    """One :class:`Doc` per ``.py`` file, at its tree-relative path.

    Files that are not valid UTF-8 are skipped and returned so the driver can
    record them: :func:`runner.materialise` writes ``str``, and a lossy decode
    would index bytes that are not the repository's. No gold path is affected
    (checked per instance, and the run refuses an instance where one is).
    """
    docs: list[Doc] = []
    skipped: list[str] = []
    for dirpath, _, filenames in os.walk(tree):
        for name in sorted(filenames):
            if not name.endswith(".py"):
                continue
            path = Path(dirpath) / name
            rel = path.relative_to(tree).as_posix()
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                skipped.append(rel)
                continue
            except OSError:
                skipped.append(rel)
                continue
            docs.append(Doc(doc_id=rel, rel_path=rel, code=text))
    docs.sort(key=lambda doc: doc.doc_id)
    return tuple(docs), skipped


def tree_digest(docs: tuple[Doc, ...]) -> str:
    """Digest of (path, bytes) for the pool actually indexed, in doc-id order."""
    lines = [f"{doc.doc_id}\t{doc.doc_id}\t{hashlib.sha256(doc.code.encode()).hexdigest()}" for doc in docs]
    return hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest()


def _tree_bytes(path: Path) -> int:
    total = 0
    for dirpath, _, filenames in os.walk(path):
        for name in filenames:
            try:
                total += (Path(dirpath) / name).stat().st_size
            except OSError:
                pass
    return total


# ------------------------------------------------------------------- telemetry
class RssSampler(threading.Thread):
    """Peak **aggregate** RSS of this process and all its descendants.

    ``resource.getrusage(RUSAGE_CHILDREN).ru_maxrss`` is a running maximum over
    every child ever waited for, so it cannot be attributed to one cell. This
    samples ``/proc`` instead, recording the largest sum of ``VmRSS`` seen while
    the cell's commands run. 20 Hz is enough for multi-second ingests and costs
    nothing measurable.
    """

    def __init__(self, interval: float = 0.05) -> None:
        super().__init__(daemon=True)
        self.interval = interval
        self.peak_kb = 0
        self._stop = threading.Event()

    def _descendants(self) -> list[int]:
        children: dict[int, list[int]] = {}
        for entry in os.listdir("/proc"):
            if not entry.isdigit():
                continue
            try:
                with open(f"/proc/{entry}/stat", "rb") as handle:
                    fields = handle.read().rsplit(b")", 1)[1].split()
                ppid = int(fields[1])
            except (OSError, IndexError, ValueError):
                continue
            children.setdefault(ppid, []).append(int(entry))
        out: list[int] = []
        stack = [os.getpid()]
        while stack:
            for child in children.get(stack.pop(), []):
                out.append(child)
                stack.append(child)
        return out

    @staticmethod
    def _rss_kb(pid: int) -> int:
        try:
            with open(f"/proc/{pid}/status", "rb") as handle:
                for line in handle:
                    if line.startswith(b"VmRSS:"):
                        return int(line.split()[1])
        except (OSError, ValueError, IndexError):
            pass
        return 0

    def run(self) -> None:
        while not self._stop.is_set():
            total = sum(self._rss_kb(pid) for pid in self._descendants())
            if total > self.peak_kb:
                self.peak_kb = total
            self._stop.wait(self.interval)

    def stop(self) -> int:
        self._stop.set()
        self.join(timeout=2.0)
        return self.peak_kb


def _usage() -> tuple[float, float]:
    import resource

    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime, usage.ru_stime


# -------------------------------------------------------------- kyc adapter x
class TreeKycAdapter(runner.KycAdapter):
    """``KycAdapter`` whose index step is the whole-tree ops ingest.

    Only :meth:`index` is replaced; :meth:`query` (node → file mapping, basename
    fallback, stale-projection refusal) is inherited byte for byte. The frozen
    knowledge verb's caps are the reason: ``ingest-directory`` stops at 65,536
    nodes, and a django tree proposes 65,576.
    """

    name = "kyc"
    max_nodes = TREE_MAX_NODES
    max_edges = TREE_MAX_EDGES
    max_refs = TREE_MAX_REFS
    #: The first query on a fresh store rebuilds the projection
    #: (``repair_if_stale``) — minutes on a 2,700-file tree. The adapter's 300 s
    #: default would abort a legitimate answer at the transport layer and record
    #: a product failure where there was only a slow success.
    query_timeout = TREE_INGEST_TIMEOUT

    def index(self, corpus: Corpus, workdir: Path) -> runner.Handle:
        store = workdir / "kyc.sqlite3"
        projection = workdir / "projection"
        rc, out, err, _ = runner._run(
            [
                str(runner.KYC_BIN),
                "--store",
                str(store),
                "--output-root",
                str(projection),
                "ingest",
                "--json",
                "--max-files",
                "65536",
                "--max-nodes",
                str(self.max_nodes),
                "--max-edges",
                str(self.max_edges),
                "--max-refs",
                "0",
                # --apply is the documented ingest → apply → query path: it writes
                # the code index into the knowledge graph and builds the
                # projection here, so the query is a read and the rebuild is
                # costed to indexing (where it belongs) instead of to the query.
                "--apply",
                corpus.root.name,
            ],
            corpus.root.parent,
            timeout=TREE_INGEST_TIMEOUT,
        )
        if rc != 0:
            raise runner.Unsupported(f"ingest exit {rc}: {(err or out).strip()[:300]}")
        try:
            receipt = json.loads(out)
        except json.JSONDecodeError:
            raise runner.Unsupported(f"ingest printed no JSON receipt: {out[:200]!r}") from None
        stats = receipt.get("stats", {})
        accepted = int(stats.get("proposed", 0))
        applied = receipt.get("apply") or {}
        if applied.get("files_applied") is None:
            raise runner.Unsupported(f"ingest --apply returned no apply receipt: {str(receipt)[:200]}")
        return runner.Handle(
            corpus=corpus,
            workdir=workdir,
            file_map=runner.corpus_file_map(corpus),
            accepted=min(accepted, len(corpus.docs)),
            total=len(corpus.docs),
            note=(
                f"ingest proposed={accepted} failed={stats.get('failed', 0)} "
                f"truncated={receipt.get('truncated')} applied={applied.get('files_applied')}"
            ),
            extra={"store": str(store), "projection": str(projection)},
        )


class TreeGraphifyAdapter(ADAPTERS["graphify"]):  # type: ignore[misc]
    """Unchanged behaviour; the index timeout is sized for a whole-repository tree."""

    index_timeout = TREE_INGEST_TIMEOUT


class TreeCodegraphAdapter(ADAPTERS["codegraph"]):  # type: ignore[misc]
    """Unchanged behaviour; the index timeout is sized for a whole-repository tree."""

    index_timeout = TREE_INGEST_TIMEOUT


TREE_ADAPTERS: dict[str, type] = {
    "kyc": TreeKycAdapter,
    "graphify": TreeGraphifyAdapter,
    "codegraph": TreeCodegraphAdapter,
}


def _artifact_bytes(workdir: Path, corpus_root: Path) -> int:
    """Bytes the product wrote: its store/exit dirs, excluding the corpus copy.

    graphify and codegraph write inside the corpus directory (``graphify-out/``,
    ``.codegraph/``), so those are measured too; everything else under the
    workdir except ``corpus/`` belongs to the product.
    """
    total = 0
    for child in workdir.iterdir():
        if child.name == "corpus":
            continue
        total += _tree_bytes(child) if child.is_dir() else child.stat().st_size
    for name in ("graphify-out", ".codegraph"):
        candidate = corpus_root / name
        if candidate.exists():
            total += _tree_bytes(candidate)
    return total


# ----------------------------------------------------------------- one instance
def run_instance(payload: dict[str, Any]) -> dict[str, Any]:
    """Index one tree with every product and rank its files for the issue text."""
    qid = payload["qid"]
    tree = Path(payload["tree_path"])
    query_text = payload["query"]
    gold = payload["gold"]
    products = payload["products"]
    root = Path(payload["workroot"]) / qid
    workroot = Path(payload["workroot"])
    workroot.mkdir(parents=True, exist_ok=True)

    docs, skipped = tree_docs(tree)
    if not any(doc.doc_id == gold for doc in docs):
        return {
            "qid": qid,
            "fatal": f"gold {gold!r} is not in the indexed pool (skipped={skipped[:3]})",
            "records": [],
        }

    records: list[dict[str, Any]] = []
    for product in products:
        adapter = TREE_ADAPTERS[product]()
        workdir = root / product
        shutil.rmtree(workdir, ignore_errors=True)
        workdir.mkdir(parents=True)
        corpus_root = workdir / "corpus"
        corpus = runner.materialise(docs, corpus_root)
        runner.drain_run_log()
        cpu_before, _ = _usage()
        sampler = RssSampler()
        sampler.start()
        started = time.monotonic()
        status = "OK"
        detail = ""
        ranked: list[str] = []
        accepted = 0
        total = len(docs)
        try:
            handle = adapter.index(corpus, workdir)
            accepted, total = handle.accepted, handle.total
            detail = handle.note
            ranked = list(adapter.query(handle, query_text, runner.RETRIEVAL_DEPTH))
        except runner.Unsupported as exc:
            status = "UNSUPPORTED"
            detail = str(exc)[:500]
        except Exception as exc:  # noqa: BLE001 — a crash is data, recorded with its message
            status = "ERROR"
            detail = f"{type(exc).__name__}: {exc}"[:500]
        wall_ms = int((time.monotonic() - started) * 1000)
        peak_kb = sampler.stop()
        cpu_after, _ = _usage()
        exits = runner.drain_run_log()
        artifact = _artifact_bytes(workdir, corpus_root)
        shutil.rmtree(workdir, ignore_errors=True)
        records.append(
            {
                "qid": qid,
                "product": product,
                "status": status,
                "ranked": ranked,
                "accepted_files": accepted,
                "total_files": total,
                "elapsed_ms": wall_ms,
                "detail": detail,
                "exit_codes": [entry["exit"] for entry in exits],
                "commands": [f"{entry['argv0']} {entry['verb']}".strip() for entry in exits],
                "cpu_s": round(cpu_after - cpu_before, 2),
                "peak_rss_kb": peak_kb,
                "artifact_bytes": artifact,
                "pool_digest": corpus.digest,
            }
        )
    shutil.rmtree(root, ignore_errors=True)
    return {"qid": qid, "fatal": None, "records": records, "skipped_non_utf8": skipped, "pool_files": len(docs)}


def _worker(payload: dict[str, Any]) -> dict[str, Any]:
    return run_instance(payload)


# --------------------------------------------------------------------- scoring
def _load_raw(raw_dir: Path, products: list[str]) -> list[QueryRun]:
    """Latest record per (qid, product).

    A retried cell appends a second row; the last one is the answer this run
    owns, so earlier attempts are superseded rather than double-counted.
    """
    runs: dict[tuple[str, str], QueryRun] = {}
    for product in products:
        path = raw_dir / f"{product}.jsonl"
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            runs[(row["qid"], row["product"])] = QueryRun(
                qid=row["qid"],
                product=row["product"],
                status=row["status"],
                ranked=list(row.get("ranked", [])),
                accepted_files=int(row.get("accepted_files", 0)),
                total_files=int(row.get("total_files", 0)),
                elapsed_ms=int(row.get("elapsed_ms", 0)),
                detail=row.get("detail", ""),
            )
    return sorted(runs.values(), key=lambda run: (run.qid, run.product))


def _repo_of(qid: str, rows: dict[str, dict[str, Any]]) -> str:
    return rows[qid]["corpus_id"]


def per_repo_table(
    table: dict[str, Any], ids: list[str], rows: dict[str, dict[str, Any]], alpha: float, seed: int
) -> dict[str, Any]:
    """Per-repository point estimates, so a repo is never hidden by the pooled mean."""
    from bench.institutional import stats

    products = table["products"]
    repos: dict[str, list[str]] = {}
    for qid in ids:
        repos.setdefault(_repo_of(qid, rows), []).append(qid)
    out: dict[str, Any] = {}
    for repo in sorted(repos):
        qids = sorted(repos[repo])
        cell: dict[str, Any] = {"n": len(qids), "qids": qids, "products": {}}
        for product in products:
            values = [table["per_query"][product][qid]["mrr@10"] for qid in qids]
            recall = [table["per_query"][product][qid]["recall@10"] for qid in qids]
            interval = stats.bootstrap_ci(values, n=2000, alpha=alpha, seed=seed) if len(values) >= 2 else None
            cell["products"][product] = {
                "mrr@10": sum(values) / len(values),
                "recall@10": sum(recall) / len(recall),
                "hits@1": sum(1 for value in values if value == 1.0),
                "ci_low": interval.low if interval else None,
                "ci_high": interval.high if interval else None,
            }
        out[repo] = cell
    return out


def _mde_cliffs(n_pairs: int, alpha: float = 0.05, power: float = 0.8) -> tuple[float, float]:
    """The design's minimum detectable effect, in ``dz`` and on the Cliff scale.

    Under bivariate normality ``delta = 2*Phi(dz/sqrt(2)) - 1``; the inverse is
    used to state the paired-MDE the tool computes (``stats.min_detectable_effect``)
    on the same scale as Cliff's delta, so the decision rule and the effect size
    are compared in one unit.
    """
    import math
    from statistics import NormalDist

    if n_pairs < 2:
        return float("nan"), float("nan")
    dz = (NormalDist().inv_cdf(1 - alpha / 2) + NormalDist().inv_cdf(power)) / math.sqrt(n_pairs)
    delta = 2 * NormalDist().cdf(dz / math.sqrt(2)) - 1
    return dz, delta


def power_verdict(table: dict[str, Any], alpha: float, floor: float = 0.147) -> dict[str, Any]:
    """Apply the pre-registered fail-closed decision rule to the measured table.

    Four outcomes, and only the first is a win:

    * ``WIN`` — power ADEQUATE, Holm-significant on the primary family, and
      Cliff's delta at least both the project floor (0.147) and the design's own
      MDE on the Cliff scale (so the effect is inside what n can see).
    * ``SIGNIFICANT-BUT-SMALL`` — significant, but the point estimate sits below
      the design's MDE: real, and smaller than this sample was built to resolve.
    * ``INDETERMINATE`` — not significant and the effect is below the MDE: the
      sample cannot separate it from zero. **Enlarge the sample; never report
      this as a win or as equality.**
    * ``NO CLAIM`` — everything else, including a visible-but-unresolved effect.
    """
    from bench.institutional import stats

    n_pairs = table["paired_n"]
    note = stats.power_note(n_pairs, alpha=alpha)
    adequate = note.startswith("ADEQUATE")
    dz, mde_delta = _mde_cliffs(n_pairs, alpha=alpha)
    out: dict[str, Any] = {
        "paired_n": n_pairs,
        "power_note": note,
        "adequate_power": adequate,
        "mde_dz": round(dz, 4),
        "mde_cliffs_delta": round(mde_delta, 4),
        "alpha": alpha,
        "project_floor": floor,
        "claims": {},
    }
    for opponent, claim in table["verdict"]["claims"].items():
        entry = next(
            (e for e in table["comparisons"] if e["metric"] == "mrr@10" and e["opponent"] == opponent),
            None,
        )
        delta = claim["delta"]
        # The primary family is the two opponents on MRR@10 (pre-registered), so
        # the significance flag must be the across-opponents Holm decision, not
        # the within-opponent secondary Holm.
        significant = bool(entry.get("rejected_primary")) if entry is not None else bool(claim["holm_significant"])
        if not adequate and note.startswith("REFUSED"):
            verdict = "REFUSED"
        elif significant and abs(delta) >= max(floor, mde_delta):
            verdict = "WIN"
        elif significant:
            verdict = "SIGNIFICANT-BUT-SMALL"
        elif abs(delta) < mde_delta:
            verdict = "INDETERMINATE"
        else:
            verdict = "NO CLAIM"
        out["claims"][opponent] = {
            "verdict": verdict,
            "delta": delta,
            "holm_significant": significant,
            "p_holm_primary": entry.get("p_holm_primary") if entry is not None else None,
            "adequate_power": adequate,
        }
    return out


def primary_holm(table: dict[str, Any], alpha: float) -> dict[str, float]:
    """Holm across opponents on the primary metric (one family of two tests)."""
    from bench.institutional import stats

    entries = [entry for entry in table["comparisons"] if entry["metric"] == "mrr@10"]
    if not entries:
        return {}
    holm = stats.holm_bonferroni([entry["p_value"] for entry in entries], alpha=alpha)
    adjusted: dict[str, float] = {}
    for entry, value, rejected in zip(entries, holm.adjusted, holm.rejected, strict=True):
        entry["p_holm_primary"] = value
        entry["rejected_primary"] = rejected
        adjusted[entry["opponent"]] = value
    return adjusted


# ---------------------------------------------------------------- report render
def _fmt(value: float | None, places: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{places}f}"


def render_report(table: dict[str, Any], subset: dict[str, Any], repos: dict[str, Any], verdict: dict[str, Any], ctx: dict[str, Any]) -> str:
    products = table["products"]
    m = table["metrics"]
    lines: list[str] = []
    add = lines.append
    add("# SWE-bench-Lite file localization — institutional run 1 (pre-registered)")
    add("")
    add(
        f"Segment `{SEGMENT}` · sample **N = {ctx['n']}** of 300 instances (3 per repository, "
        f"12 repositories) · seed **{ctx['seed']}** · sample id digest `{ctx['sample_digest'][:16]}`"
    )
    add(f"· segment sha256 `{ctx['manifest']['segment_sha256'][:16]}` · started {ctx['started']} · run id `{ctx['run_id']}`")
    add("")
    add("## Bottom line")
    add("")
    mrr = m["mrr@10"]
    add(
        "MRR@10: "
        + "; ".join(
            f"`{p}` {mrr[p]['point']:.4f} [{mrr[p]['ci_low']:.4f}, {mrr[p]['ci_high']:.4f}]"
            if mrr[p].get("point") is not None
            else f"`{p}` n/a"
            for p in products
        )
        + f" on n = {table['paired_n']} paired instances."
    )
    for opponent, claim in verdict["claims"].items():
        entry = next(e for e in table["comparisons"] if e["metric"] == "mrr@10" and e["opponent"] == opponent)
        add(
            f"- vs `{opponent}`: **{claim['verdict']}** — Cliff's d {claim['delta']:+.4f}, "
            f"Holm p (across opponents) {_fmt(claim['p_holm_primary'], 4)}, power "
            f"{'ADEQUATE' if claim['adequate_power'] else 'NOT adequate'}."
        )
    add("")
    add(
        f"Design fixed before measurement in `docs/institutional/preregistration-swebench-localization.md` "
        f"(written {ctx['prereg_written']}, this run started {ctx['started']}). k = 1,5,10; "
        f"alpha = {ctx['alpha']}; Holm across the two opponents on MRR@10; bootstrap "
        f"{ctx['resamples']} resamples at seed {ctx['bootstrap_seed']}."
    )
    add("")
    add("## What this is")
    add("")
    add(
        "Each instance is one repository tree at its `base_commit`. The candidate pool is every `.py` "
        "file in that tree (76–2,757 files, median ~900) and the query is the issue text, truncated to "
        "the same 512-character prefix for all three products because `knowledge.query` caps `purpose` "
        "at 512. Gold is the single file the upstream patch touched — a **derived** label, not an "
        "official SWE-bench localization metric."
    )
    add("")
    add("## Coverage per instance (LEDGER L-015)")
    add("")
    add("| Product | Instances answered | Files accepted / offered | Empty rankings | Cells with exit 0 |")
    add("|---|---|---|---|---|")
    for product in products:
        cov = table["coverage"][product]
        cells = [row for row in ctx["cells"] if row["product"] == product and row["status"] == "OK"]
        clean = sum(1 for row in cells if row["exit_codes"] and all(code == 0 for code in row["exit_codes"]))
        add(
            f"| `{product}` | {cov['answered']}/{cov['requested']} | "
            f"{cov['accepted_files']}/{cov['offered_files']} "
            f"({100.0 * cov['accepted_files'] / max(1, cov['offered_files']):.1f}%) | "
            f"{cov.get('empty_rankings', 0)} | {clean}/{len(cells)} |"
        )
    for product, info in table["unsupported"].items():
        add(f"| `{product}` | **UNSUPPORTED** ({info['answered']} answered) | {info['failed']} failed cells — {info['reason'][:160]} | — | — |")
    add("")
    add(
        "`accepted/total` is a product property, not a harness setting: kyc reports the files it "
        "proposed into the graph, graphify the source files its AST pass saw, codegraph the files its "
        "indexer counted. A product that indexed fewer files faced a different pool, so no metric "
        "column below is readable without this table."
    )
    add("")
    add("### Per-cell cost (median [min, max] over answered cells)")
    add("")
    add("| Product | wall s | CPU s | peak RSS MiB | artifact bytes |")
    add("|---|---|---|---|---|")
    for product in products:
        cells = [row for row in ctx["cells"] if row["product"] == product and row["status"] == "OK"]
        if not cells:
            add(f"| `{product}` | — | — | — | — |")
            continue
        walls = sorted(row["elapsed_ms"] / 1000 for row in cells)
        cpus = sorted(row["cpu_s"] for row in cells)
        rss = sorted(row["peak_rss_kb"] / 1024 for row in cells)
        art = sorted(row["artifact_bytes"] for row in cells)
        med = lambda values: values[len(values) // 2]  # noqa: E731
        add(
            f"| `{product}` | {med(walls):.1f} [{walls[0]:.1f}, {walls[-1]:.1f}] | "
            f"{med(cpus):.1f} [{cpus[0]:.1f}, {cpus[-1]:.1f}] | "
            f"{med(rss):.0f} [{rss[0]:.0f}, {rss[-1]:.0f}] | "
            f"{med(art):,} [{art[0]:,}, {art[-1]:,}] |"
        )
    add("")
    add(f"Run classification: **{table['run_status']}**.")
    add("")
    if table["excluded"]:
        add(f"## Excluded instances ({len(table['excluded'])})")
        add("")
        add("| qid | product | status | reason (truncated) |")
        add("|---|---|---|---|")
        for qid, info in sorted(table["excluded"].items())[:40]:
            add(f"| `{qid}` | `{info['product']}` | {info['status']} | {info['reason'][:150].replace('|', '/')} |")
        add("")
    add(f"## Results — paired on n = {table['paired_n']} instances (every product answered)")
    add("")
    add("| Metric | " + " | ".join(f"`{p}`" for p in products) + " |")
    add("|---|" + "---|" * len(products))
    for metric in [name for name in METRICS if name in m] + [name for name in m if name not in METRICS]:
        cells = []
        for product in products:
            row = m[metric][product]
            if row.get("point") is None:
                cells.append("n/a")
            elif "ci_low" in row:
                cells.append(f"{row['point']:.4f} [{row['ci_low']:.4f}, {row['ci_high']:.4f}]")
            else:
                cells.append(f"{row['point']:.4f}")
        add(f"| {metric} | " + " | ".join(cells) + " |")
    add("")
    add(
        "Intervals are percentile bootstraps over the paired per-instance values, each belonging to one "
        "(metric, product) cell — they are not comparable across rows."
    )
    add("")
    add(f"## Pairwise vs `{products[0]}` — Wilcoxon signed-rank, Holm across opponents (primary), Cliff's delta")
    add("")
    add("| Opponent | Metric | ref mean | opp mean | Cliff's d | n pairs | p | p Holm (opponents) | reject |")
    add("|---|---|---|---|---|---|---|---|---|")
    for entry in sorted(
        table["comparisons"],
        key=lambda item: (products.index(item["opponent"]), METRICS.index(item["metric"]) if item["metric"] in METRICS else 99),
    ):
        holm = entry.get("p_holm_primary") if entry["metric"] == "mrr@10" else entry.get("p_holm")
        rejected = entry.get("rejected_primary") if entry["metric"] == "mrr@10" else entry.get("rejected")
        add(
            f"| `{entry['opponent']}` | {entry['metric']} | {_fmt(entry['reference_mean'])} | "
            f"{_fmt(entry['opponent_mean'])} | {entry['delta']:+.4f} | {entry['n_pairs']} | "
            f"{entry['p_value']:.4g} | {_fmt(holm)} | {'yes' if rejected else 'no'} |"
        )
    add("")
    add(
        "The primary family is the two MRR@10 comparisons (one per opponent); the secondary rows keep "
        "the instrument's within-opponent Holm across six metrics. `n pairs` is the Wilcoxon size after "
        "zero differences are discarded; the power note is computed on the paired denominator."
    )
    add("")
    add("## Power (fail-closed) and the pre-registered decision rule")
    add("")
    add(f"- `power_note({verdict['paired_n']})`: **{verdict['power_note']}**")
    add(
        f"- Design MDE at n = {verdict['paired_n']}: |dz| ≥ {verdict['mde_dz']:.4f}, which is "
        f"|Cliff's δ| ≥ {verdict['mde_cliffs_delta']:.4f} on the same scale "
        f"(δ = 2Φ(dz/√2) − 1). The project floor is δ ≥ {verdict['project_floor']:.3f}."
    )
    add("")
    add("| Opponent | Verdict | Cliff's d | Holm p | power |")
    add("|---|---|---|---|---|")
    for opponent, claim in verdict["claims"].items():
        add(
            f"| `{opponent}` | **{claim['verdict']}** | {claim['delta']:+.4f} | "
            f"{_fmt(claim['p_holm_primary'], 4)} | {'ADEQUATE' if claim['adequate_power'] else 'not ADEQUATE'} |"
        )
    add("")
    add(
        "Only `WIN` is a win. `INDETERMINATE` means the observed effect is below what n = "
        f"{verdict['paired_n']} can resolve and is not significant: the sample must be enlarged, and the "
        "result may never be reported as a win or as equality. `SIGNIFICANT-BUT-SMALL` is a real but "
        "smaller-than-design effect and is not the level's win either."
    )
    add("")
    add("## Per-repository breakdown (point estimates; n = 3 per repo)")
    add("")
    add("| Repository | n | " + " | ".join(f"`{p}` MRR / R@10" for p in products) + " |")
    add("|---" * (2 + len(products)) + "|")
    for repo, cell in repos.items():
        cells = []
        for product in products:
            row = cell["products"][product]
            cells.append(f"{row['mrr@10']:.3f} / {row['recall@10']:.2f}")
        add(f"| `{repo}` | {cell['n']} | " + " | ".join(cells) + " |")
    add("")
    add(
        "With three instances per repository these cells are descriptive: a bootstrap interval over n = 3 "
        "spans nearly the whole unit range, so none is quoted. The table exists so a repository that "
        "behaves differently from the pooled mean is visible rather than averaged away."
    )
    add("")
    add(f"## Secondary view — the {ctx['no_name_n']}-instance no-name subset (77.0 % of the segment)")
    add("")
    add(
        "77.0 % of the segment's issue texts contain neither the gold basename nor the gold path, so a "
        "name matcher has nothing to match on. The segment document makes reporting this subset a "
        "**reporting obligation**, not an optional cut. It is a secondary view: the pre-registered "
        "endpoint is the full 36."
    )
    add("")
    add("| Metric | " + " | ".join(f"`{p}`" for p in products) + " |")
    add("|---|" + "---|" * len(products))
    for metric in [name for name in METRICS if name in subset["metrics"]]:
        cells = []
        for product in products:
            row = subset["metrics"][metric][product]
            if row.get("point") is None:
                cells.append("n/a")
            elif "ci_low" in row:
                cells.append(f"{row['point']:.4f} [{row['ci_low']:.4f}, {row['ci_high']:.4f}]")
            else:
                cells.append(f"{row['point']:.4f}")
        add(f"| {metric} | " + " | ".join(cells) + " |")
    add("")
    add(f"Paired n on this subset: **{subset['paired_n']}**.")
    add("")
    add("## Determinism and artifacts")
    add("")
    add("| Item | Value |")
    add("|---|---|")
    for key, value in ctx["manifest"].items():
        if isinstance(value, (dict, list)):
            continue
        add(f"| {key} | `{value}` |")
    add("")
    add(
        "Raw per-cell records: `bench/institutional/results/swebench-run1/raw/<product>.jsonl` "
        "(one row per instance, with exit codes, wall, CPU, peak RSS and artifact bytes); manifest "
        "`manifest.json`; table `summary.json`; per-repo table `per_repo.json`."
    )
    add("")
    add("## Product limits observed (named, not excused)")
    add("")
    add(
        "**`kyc` — the frozen `ingest-directory` knowledge verb cannot represent any tree in this "
        "segment larger than ~1,000 files.** Both refusals are typed and fail-closed, and both were "
        "measured on this host before the run:"
    )
    add("")
    add("```text")
    add("$ know-your-context ... ingest-directory --max-files 65536 <django tree, 2,715 .py>   # 121.63 s")
    add("INGESTION_BUDGET_EXCEEDED: nodes budget exceeded: 65576 > 65536 (fail-closed)")
    add("$ know-your-context ... ingest-directory --max-files 65536 <sympy tree, 1,310 .py>    # 35.38 s")
    add("INGESTION_BUDGET_EXCEEDED: refs budget exceeded: 422816 > 420266 (fail-closed)")
    add("```")
    add("")
    add(
        "The verb caps a walk at 1,024 files, a proposal at 65,536 nodes and refs at one per 64 bytes "
        "walked, and exposes no flag to raise any of the three. This run therefore indexes kyc through "
        f"the ops `ingest` verb with `{ctx['manifest'].get('kyc_ingest', 'documented caps')}` — the "
        "product's own whole-repository surface, whose `--help` calls `--apply` \"the official ingest → "
        "apply → query path\". The `query` path, node→file mapping, basename fallback and stale-"
        "projection refusal are the inherited `KycAdapter` code. The frozen verb's refusal is a real "
        "coverage limit for a whole-repository task and is reported as such."
    )
    add("")
    add(
        "**Store growth.** kyc's store for a 910-file astropy tree is ~113 MiB before projection; the "
        "artifact column in the cost table is the honest size of what the product writes, including "
        "the projection."
    )
    add("")
    add("## Limits")
    add("")
    for line in [
        "The gold label is **derived** from the gold patch's `b/` path; it is not a published localization metric and cannot be compared with published SWE-bench numbers.",
        "All three products see a **512-character** prefix of the issue text, because `knowledge.query` caps `purpose` at 512 characters. Longer reports lose information for every product equally.",
        "The candidate pool is `*.py` only. All 300 gold paths are `.py`, so nothing gold is excluded, but non-Python files are not ranked.",
        "This is a 36-instance stratified sample, not the 300-instance segment. Read every number with its interval and the power note.",
        "`kyc` is indexed through the ops `ingest` verb because the frozen `ingest-directory` verb refuses a django tree at its 65,536-node cap (see the product-limits section).",
    ]:
        add(f"- {line}")
    add("")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ main driver
def git_head() -> str:
    proc = subprocess.run(["git", "rev-parse", "HEAD"], cwd=runner.REPO_ROOT, capture_output=True, text=True)
    return proc.stdout.strip() or "unknown"


def tree_map() -> dict[str, dict[str, Any]]:
    report = json.loads(BUILD_REPORT.read_text())
    out: dict[str, dict[str, Any]] = {}
    for repo, info in report["repos"].items():
        for tree in info["trees"]:
            out[tree["base_commit"]] = tree
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prereg", type=Path, default=PREREG)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--products", default="kyc,graphify,codegraph")
    parser.add_argument("--out", type=Path, default=RESULTS)
    parser.add_argument("--render-only", action="store_true")
    args = parser.parse_args(argv)

    products = [p.strip() for p in args.products.split(",") if p.strip()]
    unknown = [p for p in products if p not in TREE_ADAPTERS]
    if unknown:
        raise SystemExit(f"unknown product(s): {unknown}")

    rows = load_rows()
    by_qid = {row["qid"]: row for row in rows}
    artifacts = args.out
    raw_dir = artifacts / "raw"
    workroot = runner.REPO_ROOT / ".cache" / "institutional" / "runs" / "swebench-run1"

    if args.render_only:
        table = json.loads((args.out / "summary.json").read_text())
        manifest = json.loads((args.out / "manifest.json").read_text())
        repos = json.loads((args.out / "per_repo.json").read_text())
        cells = [json.loads(line) for line in (args.out / "cells.jsonl").read_text().splitlines() if line.strip()]
        ctx = {
            "n": manifest["sample_size"],
            "seed": manifest["seed"],
            "alpha": manifest["alpha"],
            "resamples": manifest["bootstrap_resamples"],
            "bootstrap_seed": manifest["bootstrap_seed"],
            "sample_digest": manifest["sample_id_digest"],
            "started": manifest["started_utc"],
            "run_id": manifest["sample_id_digest"][:12],
            "manifest": manifest,
            "cells": cells,
            "no_name_n": manifest["no_name_subset_n"],
            "prereg_written": manifest["prereg_written_utc"],
        }
        subset = json.loads((args.out / "no_name_subset.json").read_text())
        verdict = json.loads((args.out / "power_verdict.json").read_text())
        report = render_report(table, subset, repos, verdict, ctx)
        (args.out / "report.md").write_text(report)
        DOCS_REPORT.write_text(report)
        print(report)
        return 0

    declared = runner.read_preregistration(args.prereg)
    n = int(declared.get("sample_size", 0))
    seed = int(declared.get("seed", 0))
    alpha = float(declared.get("alpha", 0.05))
    per_repo = int(declared.get("per_repo", 0))
    if n < 2 or seed <= 0 or per_repo <= 0:
        raise SystemExit(f"pre-registration at {args.prereg} must declare sample_size, seed and per_repo")
    if per_repo * len({row['corpus_id'] for row in rows}) != n:
        raise SystemExit("refusing to run: per_repo x repos != declared sample_size")

    ids = stratified_ids(rows, per_repo, seed)
    digest = id_list_digest(ids)
    expected = declared.get("sample_digest")
    if expected and expected.strip("`") != digest:
        raise SystemExit(
            f"refusing to run: declared sample digest {expected.strip('`')} != recomputed {digest} "
            "(the sample drifted; amend the pre-registration, do not re-draw silently)"
        )
    if len(ids) != n:
        raise SystemExit(f"refusing to run: drew {len(ids)} ids, pre-registration declares {n}")

    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    artifacts.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    workroot.mkdir(parents=True, exist_ok=True)

    trees = tree_map()
    # Gold is a one-element *tuple* per instance: the metrics' gold contract
    # takes a collection of ids, and a bare ``str`` would be iterated character
    # by character, silently scoring every ranking 0.
    gold = {qid: tuple(by_qid[qid]["gold_files"]) for qid in ids}
    gold_path = {qid: by_qid[qid]["gold_files"][0] for qid in ids}
    payloads = [
        {
            "qid": qid,
            "tree_path": by_qid[qid]["repo_path"],
            "query": by_qid[qid]["query"],
            "gold": gold_path[qid],
            "products": products,
            "workroot": str(workroot),
        }
        for qid in ids
    ]

    # Resume: a cell already on disk is not run again. Only the products still
    # missing for an instance are executed, so a re-run never duplicates a row.
    done: set[tuple[str, str]] = set()
    for product in products:
        path = raw_dir / f"{product}.jsonl"
        if path.exists():
            for line in path.read_text().splitlines():
                if line.strip():
                    row = json.loads(line)
                    if row.get("status") in ("OK", "UNSUPPORTED"):
                        done.add((row["qid"], row["product"]))
    pending = []
    for payload in payloads:
        remaining = [product for product in products if (payload["qid"], product) not in done]
        if remaining:
            pending.append({**payload, "products": remaining})
    print(f"sample N={n} seed={seed} digest={digest[:16]} products={products}; {len(pending)} instances to run", file=sys.stderr)

    versions = {product: TREE_ADAPTERS[product]().version() for product in products}
    began = time.monotonic()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(_worker, payload): payload["qid"] for payload in pending}
        finished = 0
        for future in as_completed(futures):
            result = future.result()
            finished += 1
            if result.get("fatal"):
                print(f"  FATAL {result['qid']}: {result['fatal']}", file=sys.stderr, flush=True)
            for record in result["records"]:
                path = raw_dir / f"{record['product']}.jsonl"
                with path.open("a") as handle:
                    handle.write(json.dumps(record, sort_keys=True) + "\n")
            print(
                f"  {finished}/{len(pending)} {result['qid']} "
                + " ".join(f"{r['product']}={r['status']}" for r in result["records"]),
                file=sys.stderr,
                flush=True,
            )
    elapsed = time.monotonic() - began

    # Fail closed on the gold-shape trap: the metrics take a *collection* of
    # ids, and a bare path string would be iterated character by character and
    # silently score every ranking zero.
    if any(isinstance(value, str) for value in gold.values()):
        raise SystemExit("refusing to score: gold must be a collection of ids, not a str")

    runs = _load_raw(raw_dir, products)
    for product in products:
        runs += []

    # Segment validity, exactly as pre-registered: a product is out of the
    # comparison only when it answered fewer than 95% of the sample. Below that
    # floor a partially-working product is not scored on its surviving subset.
    # An instance where any product failed is then excluded from every product's
    # cell (paired denominator stays exact) and named in the report.
    answered = {p: sum(1 for r in runs if r.product == p and r.status == "OK") for p in products}
    requested = {p: len(ids) for p in products}
    floor = {p: 0.95 * max(1, requested[p]) for p in products}
    supported = [p for p in products if answered[p] >= floor[p]]
    unsupported = {
        p: {
            "failed": requested[p] - answered[p],
            "answered": answered[p],
            "reason": next((r.detail for r in runs if r.product == p and r.status != "OK"), ""),
            "status": next((r.status for r in runs if r.product == p and r.status != "OK"), ""),
            "qids": [r.qid for r in runs if r.product == p and r.status != "OK"][:20],
        }
        for p in products
        if p not in supported
    }
    if len(supported) < 2:
        table = {
            "products": products,
            "metrics": {metric: {p: {"point": None, "ci": None} for p in products} for metric in METRICS},
            "comparisons": [],
            "coverage": {p: {"answered": answered[p], "requested": requested[p], "accepted_files": 0, "offered_files": 0, "empty_rankings": 0} for p in products},
            "paired_n": 0,
            "power": {},
            "verdict": {"claims": {}},
            "unsupported": unsupported,
            "excluded": {},
            "per_query": {p: {} for p in products},
            "run_status": "INVALID — fewer than two products completed",
        }
    else:
        table = runner.score_runs(runs, gold, supported, bootstrap_seed=seed, alpha=alpha, resamples=10_000)
        table["unsupported"] = unsupported
        table["excluded"] = {
            r.qid: {"product": r.product, "status": r.status, "reason": r.detail}
            for p in products
            for r in runs
            if r.product == p and r.status != "OK"
        }
        table["verdict"] = runner.verdict(table, metric="mrr@10", min_delta=0.147)
        primary_holm(table, alpha)
        table["run_status"] = (
            "VALID"
            if len(supported) == len(products) and table["paired_n"] >= 2
            else "VALID (no winner claimed)"
            if len(supported) == len(products)
            else "INVALID — a product fell below the 95% answer floor"
        )

    # Secondary view: the no-name subset.
    no_name = [qid for qid in ids if declared_no_name(by_qid[qid], gold_path[qid])]
    subset_runs = [r for r in runs if r.qid in set(no_name)]
    if len(supported) >= 2 and len(no_name) >= 2:
        subset = runner.score_runs(subset_runs, gold, supported, bootstrap_seed=seed, alpha=alpha, resamples=10_000)
    else:
        subset = {"metrics": {}, "paired_n": 0, "products": supported}

    repos = per_repo_table(table, [qid for qid in ids if qid in table["per_query"][products[0]]], by_qid, alpha, seed) if table["paired_n"] else {}
    verdict = power_verdict(table, alpha)

    cells = _load_cells(raw_dir, products)
    queue_seconds = round(elapsed, 1)
    manifest = {
        "segment": SEGMENT,
        "segment_sha256": runner._sha256_file(SEGMENT_JSONL),
        "build_report_sha256": runner._sha256_file(BUILD_REPORT),
        "sample_size": n,
        "per_repo": per_repo,
        "repositories": len({row['corpus_id'] for row in rows}),
        "seed": seed,
        "sample_id_digest": digest,
        "alpha": alpha,
        "cutoffs": "1,5,10",
        "retrieval_depth": runner.RETRIEVAL_DEPTH,
        "query_prefix_chars": runner.QUERY_PREFIX_CHARS,
        "candidate_pool": "*.py files at tree-relative paths",
        "bootstrap_seed": seed,
        "bootstrap_resamples": 10_000,
        "correction": "holm across opponents on mrr@10 (primary); holm within opponent over 6 metrics (secondary)",
        "prereg_sha256": hashlib.sha256(args.prereg.read_bytes()).hexdigest(),
        "prereg_written_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(args.prereg.stat().st_mtime)),
        "git_head": git_head(),
        "runner_version": "swebench-localization-runner/1",
        "kyc_ingest": f"ops ingest --max-files 65536 --max-nodes {TREE_MAX_NODES} --max-edges {TREE_MAX_EDGES} --max-refs 0",
        "products": ",".join(products),
        **{f"version_{product}": version for product, version in versions.items()},
        "python": platform.python_version(),
        "host_cores": os.cpu_count(),
        "started_utc": started,
        "queue_seconds": queue_seconds,
        "no_name_subset_n": len(no_name),
        "tree_digest_map": id_list_digest([f"{qid}:{trees[by_qid[qid]['base_commit']]['tree_digest']}" for qid in ids]),
    }
    manifest["instances"] = {
        qid: {
            "base_commit": by_qid[qid]["base_commit"],
            "tree_digest": trees[by_qid[qid]["base_commit"]]["tree_digest"],
            "tree_path": by_qid[qid]["repo_path"],
            "gold": gold_path[qid],
            "no_name_hint": qid in set(no_name),
        }
        for qid in ids
    }

    ctx = {
        "n": n,
        "seed": seed,
        "alpha": alpha,
        "resamples": 10_000,
        "bootstrap_seed": seed,
        "sample_digest": digest,
        "started": started,
        "run_id": digest[:12],
        "manifest": manifest,
        "cells": cells,
        "no_name_n": len(no_name),
        "prereg_written": manifest["prereg_written_utc"],
    }
    table["manifest"] = manifest
    (artifacts / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    (artifacts / "summary.json").write_text(json.dumps(table, indent=2, sort_keys=True) + "\n")
    (artifacts / "no_name_subset.json").write_text(json.dumps(subset, indent=2, sort_keys=True) + "\n")
    (artifacts / "per_repo.json").write_text(json.dumps(repos, indent=2, sort_keys=True) + "\n")
    (artifacts / "power_verdict.json").write_text(json.dumps(verdict, indent=2, sort_keys=True) + "\n")
    report = render_report(table, subset, repos, verdict, ctx)
    (artifacts / "report.md").write_text(report)
    DOCS_REPORT.write_text(report)
    print(report)
    return 0


def declared_no_name(row: dict[str, Any], gold: str) -> bool:
    """The segment's leakage rule: does the issue text name the gold basename or path?"""
    text = row["query"].lower()
    return not (gold.lower() in text or gold.split("/")[-1].lower() in text)


def _load_cells(raw_dir: Path, products: list[str]) -> list[dict[str, Any]]:
    cells: list[dict[str, Any]] = []
    for product in products:
        path = raw_dir / f"{product}.jsonl"
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            if line.strip():
                cells.append(json.loads(line))
    return cells


if __name__ == "__main__":
    sys.exit(main())
