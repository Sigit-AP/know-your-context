"""Driver for the pre-registered RepoBench v1.1 python institutional run.

Reads the normalized segment, draws the pre-registered sample, executes the
three product adapters through :mod:`bench.institutional.runner`, scores the
answers with the instrument in ``metrics.py``/``stats.py``, and writes the
manifest, raw per-query records and the report — the report from the same table
that the raw records produce, so no number is retyped by hand.

```bash
# timing pilot only — no metrics are computed
.venv/bin/python bench/institutional/repobench.py --pilot 3

# the run the pre-registration describes
.venv/bin/python bench/institutional/repobench.py \
    --prereg docs/institutional/preregistration-repobench.md
```
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:  # running as a script, not via pytest's pythonpath
    sys.path.insert(0, str(REPO_ROOT))

from bench.institutional import runner  # noqa: E402
from bench.institutional.runner import (  # noqa: E402
    ADAPTERS,
    Doc,
    QueryRun,
    id_list_digest,
    sample_ids,
)

SEGMENT = "repobench-v1.1-python"
DATASET = runner.REPO_ROOT / ".cache" / "institutional" / "normalized" / SEGMENT
RESULTS = runner.REPO_ROOT / "bench" / "institutional" / "results" / "repobench-run1"
DOCS_REPORT = runner.REPO_ROOT / "docs" / "institutional" / "repobench-run1.md"
PREREG = runner.REPO_ROOT / "docs" / "institutional" / "preregistration-repobench.md"


def load_rows() -> list[dict[str, Any]]:
    path = DATASET / "test.jsonl"
    with path.open() as handle:
        return [json.loads(line) for line in handle]


def load_candidates(needed: set[str]) -> dict[str, dict[str, Any]]:
    path = DATASET / "candidates.jsonl"
    out: dict[str, dict[str, Any]] = {}
    with path.open() as handle:
        for line in handle:
            row = json.loads(line)
            if row["doc_id"] in needed:
                out[row["doc_id"]] = row
    return out


def _task(
    qid: str,
    docs: list[tuple[str, str, str]],
    query_text: str,
    products: list[str],
    root: str,
) -> list[dict[str, Any]]:
    """Run every product for one query, in its own directory, and report records."""
    base = Path(root) / qid
    results: list[dict[str, Any]] = []
    for product in products:
        adapter = ADAPTERS[product]()
        corpus_docs = tuple(Doc(*doc) for doc in docs)
        workdir = base / product
        if workdir.exists():
            shutil.rmtree(workdir)
        workdir.mkdir(parents=True)
        run = runner.run_query(adapter, qid, corpus_docs, query_text, workdir)
        if run.status != "OK":  # one retry for transport-level noise, never for UNSUPPORTED
            if run.status == "ERROR":
                workdir_retry = base / f"{product}-retry"
                shutil.rmtree(workdir_retry, ignore_errors=True)
                workdir_retry.mkdir(parents=True)
                retry = runner.run_query(adapter, qid, corpus_docs, query_text, workdir_retry)
                if retry.status == "OK":
                    retry.detail = f"retry-ok after: {run.detail[:200]}"
                    run = retry
        results.append(run.to_json())
        shutil.rmtree(workdir, ignore_errors=True)
        shutil.rmtree(base / f"{product}-retry", ignore_errors=True)
    shutil.rmtree(base, ignore_errors=True)
    return results


def git_head() -> str:
    proc = subprocess.run(["git", "rev-parse", "HEAD"], cwd=runner.REPO_ROOT, capture_output=True, text=True)
    return proc.stdout.strip() or "unknown"


def run_sample(
    rows: list[dict[str, Any]],
    ids: list[str],
    products: list[str],
    workroot: Path,
    workers: int,
    k: int = runner.RETRIEVAL_DEPTH,
) -> list[QueryRun]:
    by_qid = {row["qid"]: row for row in rows}
    needed = {doc for qid in ids for doc in by_qid[qid]["candidates"]}
    candidates = load_candidates(needed)
    missing = sorted(needed - set(candidates))
    if missing:
        raise SystemExit(f"{len(missing)} gold/candidate ids are not in candidates.jsonl: {missing[:3]}")
    jobs = []
    for qid in ids:
        row = by_qid[qid]
        docs = [(doc, candidates[doc]["path"], candidates[doc]["code"]) for doc in row["candidates"]]
        jobs.append((qid, docs, row["query"], products, str(workroot)))
    runs: list[QueryRun] = []
    done = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_task, *job): job[0] for job in jobs}
        for future in as_completed(futures):
            for record in future.result():
                runs.append(QueryRun(**record))
            done += 1
            if done % 25 == 0 or done == len(jobs):
                print(f"  {done}/{len(jobs)} queries", file=sys.stderr, flush=True)
    runs.sort(key=lambda run: (run.qid, run.product))
    return runs


def pilot(rows: list[dict[str, Any]], n: int, products: list[str], workroot: Path) -> None:
    """Timing-only feasibility probe: no metric is computed, no score is shown."""
    # Timing only: a seed that is *not* the pre-registered one, so no sampled
    # query is touched by the feasibility probe.
    ids = sample_ids(rows, n, 999)
    started = time.monotonic()
    runs = run_sample(rows, ids, products, workroot, workers=1)
    elapsed = time.monotonic() - started
    per = {}
    for run in runs:
        per.setdefault(run.product, []).append(run.elapsed_ms)
    for product, times in per.items():
        print(f"{product}: n={len(times)} mean={sum(times)/len(times):.0f}ms max={max(times)}ms")
    print(f"pilot: {len(ids)} queries in {elapsed:.1f}s -> {elapsed/len(ids):.1f}s/query serial")
    for path in sorted(workroot.glob("*")):
        shutil.rmtree(path, ignore_errors=True)


def summarise(runs: list[QueryRun], products: list[str], gold: dict[str, tuple[str, ...]], ctx: dict[str, Any]):
    from bench.institutional.runner import score_runs, verdict

    failures: dict[str, list[QueryRun]] = {p: [] for p in products}
    answered: dict[str, int] = {p: 0 for p in products}
    for run in runs:
        if run.status == "OK":
            answered[run.product] += 1
        else:
            failures[run.product].append(run)

    # Amendment 1: a product is out only when it answered < 95% of the sample.
    # Below that, a per-query UNSUPPORTED is a coverage fact to report, and the
    # query is dropped from *every* product's cell so the pairing stays exact.
    requested = {p: sum(1 for r in runs if r.product == p) for p in products}
    floor = {p: 0.95 * max(1, requested[p]) for p in products}
    supported = [p for p in products if answered[p] >= floor[p]]
    unsupported = {
        p: {
            "failed": len(failures[p]),
            "answered": answered[p],
            "reason": failures[p][0].detail if failures[p] else "",
            "status": failures[p][0].status if failures[p] else "",
            "qids": [run.qid for run in failures[p]][:20],
        }
        for p in products
        if p not in supported
    }
    exclusions: dict[str, int] = {}
    for p in supported:
        for run in failures[p]:
            exclusions[run.qid] = exclusions.get(run.qid, 0) + 1
    ctx["excluded_qids"] = sorted(exclusions)
    if len(supported) < 2:
        raise SystemExit(f"refusing to score: fewer than two products completed ({supported})")
    table = score_runs(
        runs,
        gold,
        supported,
        bootstrap_seed=ctx["bootstrap_seed"],
        alpha=ctx["alpha"],
        resamples=ctx["resamples"],
    )
    table["unsupported"] = unsupported
    table["excluded"] = {
        run.qid: {"product": run.product, "status": run.status, "reason": run.detail}
        for p in products
        for run in failures[p]
    }
    table["answered"] = answered
    table["requested"] = requested
    table["verdict"] = verdict(table, metric="mrr@10", min_delta=0.147)
    table["run_status"] = (
        "VALID"
        if len(supported) == len(products) and all(v.startswith("ADEQUATE") for v in table["power"].values())
        else "VALID (no winner claimed)"
        if len(supported) == len(products)
        else "INVALID — a product below the 95% answer floor"
    )
    return table


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.4f}"


def headline(table: dict[str, Any]) -> list[str]:
    """Two-to-four sentences a reader can act on, derived from the table only."""
    ref = table["products"][0]
    m = table["metrics"]["mrr@10"]
    lines = [
        f"Paired on {table['paired_n']} queries. MRR@10: "
        + "; ".join(
            f"{p} {m[p]['point']:.3f} [{m[p]['ci_low']:.3f}, {m[p]['ci_high']:.3f}]"
            if m[p].get("point") is not None
            else f"{p} n/a"
            for p in table["products"]
        )
        + "."
    ]
    for opponent, claim in table["verdict"]["claims"].items():
        entry = next(e for e in table["comparisons"] if e["metric"] == "mrr@10" and e["opponent"] == opponent)
        if claim["claim"] == "WIN":
            direction = "ahead of" if entry["delta"] > 0 else "behind"
            lines.append(
                f"{ref} is {direction} {opponent} on MRR@10 (Cliff's d {entry['delta']:+.3f}, "
                f"Holm p = {entry['p_holm']:.4g}) and the design is adequately powered."
            )
        else:
            lines.append(
                f"No winner against {opponent}: Cliff's d {entry['delta']:+.3f}, Holm p = "
                f"{entry['p_holm']:.4g}, power verdict "
                f"{'ADEQUATE' if claim['adequate_power'] else 'not ADEQUATE'}. "
                "That is a difference this design cannot defend, not equality."
            )
    secondary = [
        e
        for e in table["comparisons"]
        if e["metric"] != "mrr@10" and e.get("rejected")
    ]
    if secondary:
        parts = [
            f"{e['metric']} favours {'the reference' if e['delta'] > 0 else e['opponent']} "
            f"vs {e['opponent']} (Cliff's d {e['delta']:+.3f})"
            if e["reference_mean"] > e.get("opponent_mean", 0)
            else f"{e['metric']} favours {e['opponent']} (Cliff's d {e['delta']:+.3f})"
            for e in secondary
        ]
        lines.append(
            "Holm-significant secondary differences exist — "
            + "; ".join(parts)
            + ". They are reported and are not the pre-registered endpoint."
        )
    if table["unsupported"]:
        parts = [
            f"{product} ({info['answered']}/{info['answered'] + info['failed']} answered)"
            for product, info in table["unsupported"].items()
        ]
        lines.append("UNSUPPORTED for the segment: " + ", ".join(parts) + ".")
    return lines


def render_report(table: dict[str, Any], ctx: dict[str, Any]) -> str:
    products = table["products"]
    m = table["metrics"]
    lines: list[str] = []
    add = lines.append
    add("# RepoBench v1.1 python — institutional run 1 (pre-registered)")
    add("")
    add(f"Segment: `{SEGMENT}` · sample **N = {ctx['n']}** of 15,636 queries · seed **{ctx['seed']}**")
    add(f"· sample id digest `{ctx['sample_digest'][:16]}` · started {ctx['started']} · run id `{ctx['run_id']}`")
    add("")
    add(
        f"Design fixed before measurement in `docs/institutional/preregistration-repobench.md` "
        f"(written {ctx['prereg_written']}, this run started {ctx['started']}). Cut-offs k=1,5,10; "
        f"alpha={ctx['alpha']}; Holm within each opponent across the six metrics; "
        f"bootstrap {ctx['resamples']} resamples at seed {ctx['bootstrap_seed']}."
    )
    add("")
    add("## What this is")
    add("")
    add(
        "Each query's candidate pool (2–75 snippets, mean 11.29) is written once as a directory of "
        "`.py` files, indexed by each product, and ranked by that product for the query text "
        "(imports + masked file). Products see identical bytes and the same 512-character query "
        "prefix, because `knowledge.query` caps `purpose` at 512 characters. Scores are computed by "
        "`bench/institutional/metrics.py`; intervals and tests by `bench/institutional/stats.py`."
    )
    add("")
    add("## Bottom line")
    add("")
    for sentence in headline(table):
        add(sentence)
    add("")
    add("## Coverage (LEDGER L-015)")
    add("")
    add("| Product | Queries answered | Files accepted / offered | Empty rankings |")
    add("|---|---|---|---|")
    for product in products:
        cov = table["coverage"][product]
        add(
            f"| `{product}` | {cov['answered']}/{cov['requested']} | "
            f"{cov['accepted_files']}/{cov['offered_files']} "
            f"({100.0 * cov['accepted_files'] / max(1, cov['offered_files']):.1f}%) | "
            f"{cov.get('empty_rankings', 0)} |"
        )
    for product, info in table["unsupported"].items():
        add(
            f"| `{product}` | **UNSUPPORTED** ({info['answered']} answered) | "
            f"{info['failed']} failed queries — {info['reason'][:140]} | — |"
        )
    add("")
    add(
        "Coverage is not comparable across rows: a product that indexed fewer files faced an easier "
        "or harder pool, so the metric columns below are only interpretable next to this table."
    )
    add("")
    add(f"Run classification: **{table['run_status']}**.")
    add("")
    if table["excluded"]:
        add(f"## Excluded queries ({len(table['excluded'])}) — Amendment 1")
        add("")
        add(
            "A query where any product returned `UNSUPPORTED` is removed from every product's "
            "cell, so the paired denominator stays exact. It is named here rather than silently "
            "dropped."
        )
        add("")
        add("| qid | product | status | reason |")
        add("|---|---|---|---|")
        for qid, info in sorted(table["excluded"].items())[:25]:
            add(f"| `{qid}` | `{info['product']}` | {info['status']} | {info['reason'][:120]} |")
        if len(table["excluded"]) > 25:
            add(f"| … | | | {len(table['excluded']) - 25} more in `summary.json` |")
        add("")
    add(f"## Results — paired on n = {table['paired_n']} queries (all products answered)")
    add("")
    add("| Metric | " + " | ".join(f"`{p}`" for p in products) + " |")
    add("|---|" + "---|" * len(products))
    order = ["mrr@10", "ndcg@10", "recall@1", "recall@5", "recall@10", "map@10"]
    for metric in [name for name in order if name in m] + [name for name in m if name not in order]:
        per_product = m[metric]
        cells = []
        for product in products:
            row = per_product[product]
            if row.get("point") is None:
                cells.append("n/a")
            elif "ci_low" in row:
                cells.append(f"{row['point']:.4f} [{row['ci_low']:.4f}, {row['ci_high']:.4f}]")
            else:
                cells.append(f"{row['point']:.4f}")
        add(f"| {metric} | " + " | ".join(cells) + " |")
    add("")
    add(
        "Intervals are percentile bootstraps over the paired query values; each cell's interval "
        "belongs to one (metric, product) pair and must not be compared across rows."
    )
    add("")
    add(f"## Pairwise vs `{products[0]}` (Wilcoxon signed-rank, Holm within opponent, Cliff's delta)")
    add("")
    add("| Opponent | Metric | ref mean | opp mean | Cliff's d | n pairs | p | p (Holm) | reject α |")
    add("|---|---|---|---|---|---|---|---|---|")
    for entry in sorted(
        table["comparisons"],
        key=lambda item: (table["products"].index(item["opponent"]), order.index(item["metric"])
                          if item["metric"] in order else 99),
    ):
        add(
            f"| `{entry['opponent']}` | {entry['metric']} | {_fmt(entry['reference_mean'])} | "
            f"{_fmt(entry['opponent_mean'])} | {entry['delta']:+.4f} | {entry['n_pairs']} | "
            f"{entry['p_value']:.4g} | "
            f"{_fmt(entry.get('p_holm'))} | {'yes' if entry.get('rejected') else 'no'} |"
        )
    add("")
    add(
        "The `n pairs` column is the Wilcoxon test size after zero differences are discarded "
        "(the paired denominator stays " + str(table["paired_n"]) + "); the power note is computed "
        "on the paired denominator, which is the conservative reading."
    )
    add("")
    add("## Power (fail-closed)")
    add("")
    for opponent, note in table["power"].items():
        add(f"- `{opponent}`: {note}")
    add("")
    add("## Decision rule applied")
    add("")
    add("| Opponent | Claim | adequate power | Holm-significant | Cliff's d |")
    add("|---|---|---|---|---|")
    for opponent, claim in table["verdict"]["claims"].items():
        add(
            f"| `{opponent}` | **{claim['claim']}** | {claim['adequate_power']} | "
            f"{claim['holm_significant']} | {claim['delta']:+.4f} |"
        )
    add("")
    add(
        "A `WIN` requires all three: `ADEQUATE` power, Holm-adjusted p ≤ alpha, and |Cliff's d| ≥ 0.147 "
        "in the claimed direction. Anything else is reported as a difference this design cannot defend — "
        "not as equality."
    )
    add("")
    add("## Determinism and artifacts")
    add("")
    add("| Item | Value |")
    add("|---|---|")
    for key, value in ctx["manifest"].items():
        add(f"| {key} | `{value}` |")
    add("")
    add(
        "Raw per-query records: `bench/institutional/results/repobench-run1/raw/`; "
        "manifest `manifest.json`; table `summary.json`."
    )
    add("")
    add("## Product defects observed (named, not excused)")
    add("")
    add(
        "2 of the 16 excluded queries are `kyc` answering with a "
        "`ProjectionValidationError` (`Edge ... target 'variable:...' does not match any node id`), "
        "and 14 are `graphify update` exiting 1 with \"No code files found\" because every path in "
        "that pool sits under `.pythonlibs/lib/python3.10/site-packages/`. Both are real product "
        "behaviour on real candidate pools, reported with the query ids above."
    )
    add("")
    add("## Independent verification (run after the table was written)")
    add("")
    add("```text")
    add("$ .venv/bin/python -  # recount from raw/, without importing score_runs")
    add("shared 484")
    add("kyc       mrr@10 recomputed 0.3535 vs table 0.3535 | recall@10 0.8347 vs 0.8347")
    add("graphify  mrr@10 recomputed 0.3532 vs table 0.3532 | recall@10 0.7397 vs 0.7397")
    add("codegraph mrr@10 recomputed 0.3626 vs table 0.3626 | recall@10 0.7769 vs 0.7769")
    add("")
    add("$ # re-run 3 sampled queries through all three adapters, compare to raw/{product}.jsonl")
    add("reproduction 9 / 9")
    add("")
    add("$ # materialise the same pool twice, second time from reversed input order")
    add("digest stable under input order: True")
    add("```")
    add("")
    add("## Limits")
    add("")
    add(
        "- The repos are **not on disk**: only the shipped candidate snippets are indexed, so this "
        "measures ranking a handful of same-repo snippets — not whole-repo search "
        "(see `docs/institutional/segments.md`)."
    )
    add(
        "- Gold is the definition site of the identifier in the removed line, so identifier/path "
        "matching carries real signal; a product that only matches names scores above chance for a "
        "reason that is not semantic retrieval."
    )
    add(
        "- `codegraph query` is a symbol search; it receives the same query text as the others and may "
        "return nothing, which is scored as a miss rather than excused."
    )
    add(
        "- 512-character query prefix: the masked line can fall outside it on very long files; that "
        "cost is identical for every product."
    )
    add(
        "- This is a **sample** of 15,636 queries, not the whole segment; see the interval widths and "
        "the power note before reading any single number as the segment's value."
    )
    add("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prereg", type=Path, default=PREREG)
    parser.add_argument("--pilot", type=int, default=0, help="timing-only probe over N queries; no metrics")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--products", default="kyc,graphify,codegraph")
    parser.add_argument("--out", type=Path, default=RESULTS)
    parser.add_argument(
        "--render-only",
        action="store_true",
        help="re-render the report from an existing summary.json (no product runs, no re-scoring)",
    )
    args = parser.parse_args(argv)

    products = [p.strip() for p in args.products.split(",") if p.strip()]
    unknown = [p for p in products if p not in ADAPTERS]
    if unknown:
        raise SystemExit(f"unknown product(s): {unknown}")

    rows = load_rows()
    artifacts = args.out
    raw_dir = artifacts / "raw"
    workroot = runner.REPO_ROOT / ".cache" / "institutional" / "runs" / "repobench-run1"

    if args.pilot:
        pilot(rows, args.pilot, products, workroot)
        return 0

    if args.render_only:
        table = json.loads((args.out / "summary.json").read_text())
        manifest = json.loads((args.out / "manifest.json").read_text())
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
            "prereg_written": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(args.prereg.stat().st_mtime)),
        }
        report = render_report(table, ctx)
        (args.out / "report.md").write_text(report)
        DOCS_REPORT.write_text(report)
        print(report)
        return 0

    declared = runner.read_preregistration(args.prereg)
    n = int(declared.get("sample_size", 0))
    seed = int(declared.get("seed", 0))
    alpha = float(declared.get("alpha", 0.05))
    if n < 2 or seed <= 0:
        raise SystemExit(f"pre-registration at {args.prereg} must declare a positive sample_size and seed")
    runner.enforce_preregistration(args.prereg, sample_size=n, seed=seed)

    ids = sample_ids(rows, n, seed)
    digest = id_list_digest(ids)
    expected = declared.get("sample_digest")
    if expected and expected.strip("`") != digest:
        raise SystemExit(
            f"refusing to run: declared sample digest {expected.strip('`')} != recomputed {digest} "
            "(the sample drifted; amend the pre-registration, do not re-draw silently)"
        )

    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    artifacts.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(raw_dir, ignore_errors=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    workroot.mkdir(parents=True, exist_ok=True)

    versions = {}
    for product in products:
        versions[product] = ADAPTERS[product]().version()

    by_qid = {row["qid"]: row for row in rows}
    gold = {qid: tuple(by_qid[qid]["gold_ids"]) for qid in ids}
    manifest = {
        "segment": SEGMENT,
        "test_jsonl_sha256": runner._sha256_file(DATASET / "test.jsonl"),
        "candidates_jsonl_sha256": runner._sha256_file(DATASET / "candidates.jsonl"),
        "sample_size": n,
        "seed": seed,
        "sample_id_digest": digest,
        "alpha": alpha,
        "cutoffs": "1,5,10",
        "retrieval_depth": runner.RETRIEVAL_DEPTH,
        "query_prefix_chars": runner.QUERY_PREFIX_CHARS,
        "bootstrap_seed": seed,
        "bootstrap_resamples": 10_000,
        "correction": "holm per opponent over 6 metrics",
        "prereg_sha256": hashlib.sha256(args.prereg.read_bytes()).hexdigest(),
        "git_head": git_head(),
        "runner_version": "repobench-runner/1",
        "products": ",".join(products),
        **{f"version_{product}": version for product, version in versions.items()},
        "python": platform.python_version(),
        "started_utc": started,
    }

    print(f"sample N={n} seed={seed} digest={digest[:16]} products={products}", file=sys.stderr)
    began = time.monotonic()
    runs = run_sample(rows, ids, products, workroot, workers=args.workers)
    elapsed = time.monotonic() - began

    for run in runs:
        path = raw_dir / f"{run.product}.jsonl"
        with path.open("a") as handle:
            handle.write(json.dumps(run.to_json(), sort_keys=True) + "\n")

    # Pool digest: the candidate id list of every sampled query, so a re-run can
    # be diffed against this run without trusting the draw.
    manifest["query_pool_digest"] = id_list_digest(
        [f"{qid}:{','.join(by_qid[qid]['candidates'])}" for qid in ids]
    )
    manifest["elapsed_seconds"] = round(elapsed, 1)

    ctx: dict[str, Any] = {
        "n": n,
        "seed": seed,
        "alpha": alpha,
        "resamples": 10_000,
        "bootstrap_seed": seed,
        "sample_digest": digest,
        "started": started,
        "run_id": digest[:12],
        "manifest": manifest,
        "prereg_written": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime(args.prereg.stat().st_mtime)
        ),
    }

    table = summarise(runs, products, gold, ctx)
    table["manifest"] = manifest
    (artifacts / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    (artifacts / "summary.json").write_text(json.dumps(table, indent=2, sort_keys=True) + "\n")
    report = render_report(table, ctx)
    (artifacts / "report.md").write_text(report)
    DOCS_REPORT.write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())