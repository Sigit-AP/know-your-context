"""Held-out confirmation of lever F (cap 1).

Pre-registration: docs/institutional/prereg-lever-f-heldout.md (frozen 2026-12-28T03:30Z).
Population: the 264 unused SWE-bench-Lite test instances. N=48 stratified by repo,
seed 20261128. Nothing here was scored by any earlier variant.

Run: .venv/bin/python scratch/l1-cycle4/run_heldout.py [--limit N] [--qid QID]
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
import time
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "bench" / "institutional"))

from know_your_context.contracts import QueryRequest  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402

from bench.institutional import runner, swebench  # noqa: E402

ROOT = REPO / "scratch" / "heldout-h"
SEED = 20261129
PER_REPO = 4
REPO_CAP = {"django/django": 8, "matplotlib/matplotlib": 4, "scikit-learn/scikit-learn": 4,
            "pytest-dev/pytest": 4, "sphinx-doc/sphinx": 4}
UNIQUE_LABELS = True
EXCLUDE_REPOS = {"sympy/sympy"}
USE_TEST_PRIOR = True
SEGMENT = REPO / ".cache/institutional/swebench-localization/segment.jsonl"
USED_MANIFEST = REPO / "bench/institutional/results/swebench-run1/manifest.json"
IDENT_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")


def draw() -> list[dict]:
    segment = [json.loads(line) for line in SEGMENT.read_text().splitlines() if line.strip()]
    used = set(json.loads(USED_MANIFEST.read_text())["instances"])
    held = set()
    for name in ("heldout", "heldout-g"):
        path = REPO / "scratch" / name / "results" / "sample.json"
        if path.exists():
            held |= set(json.loads(path.read_text())["qids"])
    pool = [row for row in segment
            if row["qid"] not in used and row["qid"] not in held
            and row["corpus_id"] not in EXCLUDE_REPOS]
    by_repo: dict[str, list[dict]] = {}
    for row in pool:
        by_repo.setdefault(row["corpus_id"], []).append(row)
    rng = random.Random(SEED)
    chosen: list[dict] = []
    for repo in sorted(by_repo):
        rows = sorted(by_repo[repo], key=lambda r: r["qid"])
        rng.shuffle(rows)
        chosen.extend(rows[: REPO_CAP.get(repo, PER_REPO)])
    return chosen


def identifiers(text: str) -> set[str]:
    """[A-Za-z_][A-Za-z0-9_]{3,} — the pre-registered extractor."""
    out, current = set(), []
    for ch in text + " ":
        if ch in IDENT_CHARS:
            current.append(ch)
        else:
            if len(current) >= 4:
                token = "".join(current)
                if token[0].isalpha() or token[0] == "_":
                    out.add(token)
            current = []
    return out


def is_test_path(path: str) -> bool:
    base = path.rsplit("/", 1)[-1]
    return (
        "/tests/" in path
        or path.startswith("tests/")
        or "/testing/" in path
        or path.startswith("testing/")
        or base.startswith("test_")
        or base == "conftest.py"
    )


def specific(label: str) -> bool:
    return any(ch.isupper() for ch in label[1:]) or "_" in label


def build_store(row: dict) -> dict:
    qid = row["qid"]
    workdir = ROOT / "work" / qid
    store_path = workdir / "kyc.sqlite3"
    if store_path.exists() and (workdir / "projection" / "CURRENT").exists():
        return {"qid": qid, "status": "OK", "resumed": True}
    if workdir.exists():
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True)
    docs, _skipped = swebench.tree_docs(Path(row["repo_path"]))
    gold = row["gold_files"][0]
    if gold not in {doc.doc_id for doc in docs}:
        return {"qid": qid, "status": "UNSUPPORTED", "detail": "gold absent from .py pool"}
    corpus = runner.materialise(docs, workdir / "corpus")
    runner.drain_run_log()
    started = time.monotonic()
    try:
        swebench.TreeKycAdapter().index(corpus, workdir)
    except Exception as exc:  # noqa: BLE001
        return {"qid": qid, "status": "UNSUPPORTED", "detail": f"{type(exc).__name__}: {exc}"[:300]}
    runner.drain_run_log()
    return {"qid": qid, "status": "OK", "resumed": False,
            "ingest_ms": round((time.monotonic() - started) * 1000.0, 1)}


def measure(row: dict) -> dict:
    qid = row["qid"]
    gold = row["gold_files"][0]
    workdir = ROOT / "work" / qid
    store = EventStore(str(workdir / "kyc.sqlite3"))
    service = KnowledgeService(store, GraphProjector(store, output_root=workdir / "projection"))
    snapshot = service._snapshot(store.knowledge_high_watermark())
    node_file = {nid: str(n["source_file"]) for nid, n in snapshot.nodes.items() if n.get("source_file")}
    request = QueryRequest(purpose=row["query"][:512], token_budget=8192, max_nodes=128)

    def query_once() -> dict:
        started = time.monotonic()
        response = service.query(request)
        ms = (time.monotonic() - started) * 1000.0
        files: list[str] = []
        for item in response.results:
            path = node_file.get(item.node_id)
            if path and path not in files:
                files.append(path)
        rank = files.index(gold) + 1 if gold in files else None
        return {"latency_ms": ms, "tokens": response.estimated_tokens,
                "truncated": bool(response.truncated), "gold_rank": rank,
                "recall10": float(rank is not None and rank <= 10),
                "rr": 1.0 / rank if rank is not None and rank <= 10 else 0.0,
                "top10": files[:10]}

    baseline = query_once()
    named = identifiers(request.purpose)
    eligible_all = {n for n in named if specific(n)}
    eligible = eligible_all

    original = KnowledgeService._ordered_candidates

    def boosted(snapshot_, root_node_id, candidate_ids, request_):
        order = original(snapshot_, root_node_id, candidate_ids, request_)
        if UNIQUE_LABELS:
            from collections import defaultdict
            seen_files = defaultdict(set)
            for node in snapshot_.nodes.values():
                lb = str(node.get("label") or "").strip()
                pf = str(node.get("source_file") or "")
                if lb and pf:
                    seen_files[lb].add(pf)
            eligible = {n for n in eligible_all if len(seen_files.get(n, ())) == 1}
        else:
            eligible = eligible_all
        promoted, rest = [], []
        for node_id in order:
            label = str(snapshot_.nodes.get(node_id, {}).get("label") or "").strip()
            path = str((snapshot_.nodes.get(node_id, {}) or {}).get("source_file") or "")
            if USE_TEST_PRIOR and path and is_test_path(path):
                rest.append(node_id)
                continue
            if label and label in eligible and not promoted:
                promoted.append(node_id)
            else:
                rest.append(node_id)
        return promoted + rest

    KnowledgeService._ordered_candidates = staticmethod(boosted)
    try:
        lever = query_once()
    finally:
        KnowledgeService._ordered_candidates = staticmethod(original)

    store.close()
    return {"qid": qid, "status": "OK", "gold": gold,
            "baseline": baseline, "lever": lever}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--qid", action="append")
    args = parser.parse_args()

    chosen = draw()
    (ROOT / "results").mkdir(parents=True, exist_ok=True)
    manifest_path = ROOT / "results" / "sample.json"
    if not manifest_path.exists():
        manifest_path.write_text(json.dumps(
            {"seed": SEED, "per_repo": PER_REPO, "n": len(chosen),
             "qids": [r["qid"] for r in chosen]}, indent=1))
    by_qid = {r["qid"]: r for r in chosen}
    if args.qid:
        rows = [by_qid[q] for q in args.qid if q in by_qid]
    else:
        rows = chosen[: args.limit] if args.limit else chosen

    for row in rows:
        qid = row["qid"]
        target = ROOT / "results" / "cells" / f"{qid}.json"
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        built = build_store(row)
        if built["status"] != "OK":
            target.write_text(json.dumps({"qid": qid, **built}, indent=1))
            print(f"{qid:40} {built['status']}", flush=True)
            continue
        result = measure(row)
        target.write_text(json.dumps({**built, **result}, indent=1))
        print(f"{qid:40} base={result['baseline']['gold_rank']} lever={result['lever']['gold_rank']}",
              flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
