"""Run the frozen cycle-4 levers on the declared 36-instance SWE sample."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO))

from bench.institutional import runner, stats, swebench  # noqa: E402

from know_your_context.contracts import QueryRequest  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.retrieval import query_terms  # noqa: E402
from know_your_context.retrieval_levers import (  # noqa: E402
    replace_with_direct_neighbours,
    rerank_weak_symbol_paths,
)
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402

ROOT = REPO / "scratch" / "l1-cycle4"
WORK = ROOT / "work"
INSTANCES = ROOT / "results" / "instances"
PREREG = REPO / "docs" / "institutional" / "prereg-cycle4.md"
RUN2 = REPO / "bench" / "institutional" / "results" / "swebench-run2" / "raw" / "kyc.jsonl"
RUN1 = REPO / "bench" / "institutional" / "results" / "swebench-run1" / "raw"
REPS = 3


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def code_path(node: dict[str, Any]) -> str:
    for item in node.get("provenance") or ():
        if isinstance(item, str) and item.startswith("code://"):
            return item[len("code://") :].partition("#L")[0]
    return ""


def artifact_bytes(root: Path) -> int:
    store = root / "kyc.sqlite3"
    projection = root / "projection"
    return store.stat().st_size + sum(path.stat().st_size for path in projection.rglob("*") if path.is_file())


def evidence_bytes(store: Path) -> dict[str, int]:
    with sqlite3.connect(f"file:{store}?mode=ro", uri=True) as conn:
        rows = conn.execute("SELECT name, COALESCE(sum(pgsize), 0) FROM dbstat GROUP BY name").fetchall()
    return {str(name): int(size) for name, size in rows}


def build_store(qid: str) -> dict[str, Any]:
    row = next(row for row in swebench.load_rows() if row["qid"] == qid)
    workdir = WORK / qid
    store = workdir / "kyc.sqlite3"
    if store.exists() and (workdir / "projection" / "CURRENT").exists():
        return {"qid": qid, "status": "OK", "resumed": True}
    if workdir.exists():
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True)
    docs, skipped = swebench.tree_docs(Path(row["repo_path"]))
    gold = row["gold_files"][0]
    if gold not in {doc.doc_id for doc in docs}:
        return {"qid": qid, "status": "UNSUPPORTED", "detail": "gold absent from .py pool"}
    corpus = runner.materialise(docs, workdir / "corpus")
    runner.drain_run_log()
    started = time.monotonic()
    try:
        handle = swebench.TreeKycAdapter().index(corpus, workdir)
    except Exception as exc:  # an ingest refusal is a measured cell, not a hidden skip
        return {
            "qid": qid,
            "status": "UNSUPPORTED",
            "detail": f"{type(exc).__name__}: {exc}"[:500],
            "commands": runner.drain_run_log(),
        }
    commands = runner.drain_run_log()
    return {
        "qid": qid,
        "status": "OK",
        "resumed": False,
        "gold": gold,
        "query_prefix_sha256": hashlib.sha256(row["query"][:512].encode()).hexdigest(),
        "tree_path": row["repo_path"],
        "base_commit": row["base_commit"],
        "tree_digest": swebench.tree_digest(docs),
        "pool_digest": corpus.digest,
        "accepted_files": handle.accepted,
        "total_files": handle.total,
        "skipped_non_utf8": skipped,
        "ingest_elapsed_ms": round((time.monotonic() - started) * 1000, 3),
        "ingest_commands": commands,
        "ingest_detail": handle.note,
        "store_bytes": store.stat().st_size,
        "store_sha256": sha256(store),
    }


class Context:
    def __init__(self, qid: str, lever: str, variant: str) -> None:
        self.qid = qid
        self.lever = lever
        self.variant = variant
        self.row = next(row for row in swebench.load_rows() if row["qid"] == qid)
        self.gold = self.row["gold_files"][0]
        self.root = ROOT / "ab-work" / qid / f"{lever}-{variant}"
        # the copy below lands inside ``self.root``; creating only its parent
        # left the directory missing and every instance failed with ENOENT.
        self.root.mkdir(parents=True, exist_ok=True)
        source = WORK / qid
        shutil.copy2(source / "kyc.sqlite3", self.root / "kyc.sqlite3")
        shutil.copytree(source / "projection", self.root / "projection", dirs_exist_ok=True)
        docs, _ = swebench.tree_docs(Path(self.row["repo_path"]))
        self.file_map = {doc.doc_id: doc.doc_id for doc in docs}
        self.by_base: dict[str, str | None] = {}
        for rel in self.file_map:
            base = Path(rel).name
            self.by_base[base] = rel if base not in self.by_base else None
        with sqlite3.connect(f"file:{self.root / 'kyc.sqlite3'}?mode=ro", uri=True) as conn:
            self.sql_path = dict(
                conn.execute(
                    "SELECT n.node_id, p.path FROM nodes n "
                    "JOIN symbols s ON s.node_pk=n.node_pk JOIN paths p ON p.path_id=s.path_id"
                )
            )
        self.store = EventStore(self.root / "kyc.sqlite3")
        self.service = KnowledgeService(self.store, GraphProjector(self.store, output_root=self.root / "projection"))
        self.snapshot = self.service._snapshot(self.store.knowledge_high_watermark())
        self.node_file = {
            node_id: path
            for node_id, node in self.snapshot.nodes.items()
            if (path := self.path(node_id, node.get("label"))) is not None
        }
        self.adjacency = self._adjacency() if lever == "A" and variant == "lever" else {}
        self.capture: dict[str, Any] = {}
        self.original = KnowledgeService._ordered_candidates
        self.request = QueryRequest(purpose=self.row["query"][:512], token_budget=8192, max_nodes=128)

    def path(self, node_id: str, label: Any = None) -> str | None:
        rel = self.sql_path.get(node_id)
        if rel is None and label:
            rel = self.by_base.get(str(label).strip())
        return rel if rel in self.file_map else None

    def _adjacency(self) -> dict[str, set[str]]:
        adjacency: dict[str, set[str]] = {}
        with sqlite3.connect(f"file:{self.root / 'kyc.sqlite3'}?mode=ro", uri=True) as conn:
            rows = conn.execute(
                "SELECT ns.node_id, nt.node_id FROM graph_edges e "
                "JOIN nodes ns ON ns.node_pk=e.source_pk JOIN nodes nt ON nt.node_pk=e.target_pk "
                "JOIN kinds k ON k.kind_id=e.kind_id WHERE k.kind IN ('calls','imports')"
            )
            for source_id, target_id in rows:
                source = self.node_file.get(str(source_id))
                target = self.node_file.get(str(target_id))
                if source is None or target is None or source == target:
                    continue
                adjacency.setdefault(source, set()).add(target)
                adjacency.setdefault(target, set()).add(source)
        return adjacency

    def _ordered(self, snapshot: Any, root_node_id: str, candidate_ids: set[str], request: QueryRequest) -> list[str]:
        baseline = self.original(snapshot, root_node_id, candidate_ids, request)
        baseline_files = {self.node_file[nid] for nid in candidate_ids if nid in self.node_file}
        if self.variant == "baseline":
            self.capture = {
                "baseline_candidate_files": sorted(baseline_files),
                "gold_in_candidates": self.gold in baseline_files,
            }
            return baseline
        if self.lever == "A":
            terms = query_terms(request.purpose)
            for tag in request.context_tags:
                terms.extend(query_terms(tag))
            hits = list(snapshot.index.rank(terms))
            changed, candidates, audit = replace_with_direct_neighbours(
                ranked_hits=hits,
                candidate_ids=candidate_ids,
                nodes=snapshot.nodes,
                adjacency=self.adjacency,
                baseline_order=baseline,
                limit=8,
            )
            candidate_ids.clear()
            candidate_ids.update(candidates)
            changed_ids = {hit.node_id for hit in changed}
            unranked = [node_id for node_id in candidates if node_id not in changed_ids]
            names, modules = KnowledgeService._import_evidence(request)
            unranked.sort(
                key=lambda node_id: KnowledgeService._candidate_sort_key(
                    snapshot.nodes.get(node_id, {}), names, modules
                )
            )
            files = {self.node_file[nid] for nid in candidates if nid in self.node_file}
            self.capture = {
                "baseline_candidate_files": sorted(baseline_files),
                "candidate_files": sorted(files),
                "gold_in_candidates": self.gold in files,
                "gold_baseline_candidate": self.gold in baseline_files,
                "added_paths": list(audit.added_paths),
                "removed_paths": list(audit.removed_paths),
            }
            return KnowledgeService._aggregate_candidates(changed, candidates, snapshot.nodes, unranked)

        node_by_path = {self.node_file[node_id]: node_id for node_id in baseline if node_id in self.node_file}
        ranked_paths = list(dict.fromkeys(node_by_path))[:10]
        symbol_terms = {
            path: {
                str(snapshot.nodes[node_id].get("label") or "")
                for node_id, node_path in self.node_file.items()
                if node_path == path
            }
            for path in ranked_paths
        }
        reranked = rerank_weak_symbol_paths(ranked_paths, request.purpose, symbol_terms)
        position = {path: index for index, path in enumerate(reranked)}
        head = [node_id for node_id in baseline if node_id in self.node_file and self.node_file[node_id] in position]
        head.sort(key=lambda node_id: position[self.node_file[node_id]])
        tail = [node_id for node_id in baseline if node_id not in set(head)]
        self.capture = {
            "baseline_candidate_files": sorted(baseline_files),
            "gold_in_candidates": self.gold in baseline_files,
            "baseline_ranked_paths": ranked_paths,
            "reranked_paths": reranked,
            "rank1_pinned": ranked_paths[:1] == reranked[:1],
        }
        return head + tail

    def query(self) -> dict[str, Any]:
        KnowledgeService._ordered_candidates = staticmethod(self._ordered)
        started = time.monotonic()
        try:
            response = self.service.query(self.request)
        finally:
            KnowledgeService._ordered_candidates = staticmethod(self.original)
        elapsed_ms = (time.monotonic() - started) * 1000.0
        files: list[str] = []
        for item in response.results:
            path = self.path(item.node_id, item.summary)
            if path and path not in files:
                files.append(path)
        rank = files.index(self.gold) + 1 if self.gold in files else None
        return {
            "latency_ms": elapsed_ms,
            "estimated_tokens": response.estimated_tokens,
            "truncated": response.truncated,
            "gold_rank": rank,
            "recall10": float(rank is not None and rank <= 10),
            "rr": 1.0 / rank if rank is not None and rank <= 10 else 0.0,
            "files": files,
            "top10": files[:10],
            "capture": dict(self.capture),
        }

    def close(self) -> None:
        KnowledgeService._ordered_candidates = staticmethod(self.original)
        self.store.close()


def measure_pair(qid: str, lever: str) -> dict[str, Any]:
    baseline = Context(qid, lever, "baseline")
    variant = Context(qid, lever, "lever")
    contexts = {"baseline": baseline, "lever": variant}
    artifact_before = {name: artifact_bytes(ctx.root) for name, ctx in contexts.items()}
    evidence_before = {name: evidence_bytes(ctx.root / "kyc.sqlite3") for name, ctx in contexts.items()}
    try:
        for ctx in contexts.values():
            ctx.query()
        records: dict[str, list[dict[str, Any]]] = {"baseline": [], "lever": []}
        for rep in range(REPS):
            order = ("baseline", "lever") if rep % 2 == 0 else ("lever", "baseline")
            for name in order:
                record = contexts[name].query()
                record["rep"] = rep + 1
                records[name].append(record)
        artifact_after = {name: artifact_bytes(ctx.root) for name, ctx in contexts.items()}
        evidence_after = {name: evidence_bytes(ctx.root / "kyc.sqlite3") for name, ctx in contexts.items()}
        return {
            "raw": records,
            "artifact_before": artifact_before,
            "artifact_after": artifact_after,
            "artifact_delta": {name: artifact_after[name] - artifact_before[name] for name in contexts},
            "evidence_delta": {
                name: {
                    key: evidence_after[name].get(key, 0) - evidence_before[name].get(key, 0)
                    for key in set(evidence_before[name]) | set(evidence_after[name])
                }
                for name in contexts
            },
        }
    finally:
        variant.close()
        baseline.close()
        shutil.rmtree(baseline.root.parent, ignore_errors=True)


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    manifest = json.loads((REPO / "bench/institutional/results/swebench-run1/manifest.json").read_text())
    rows = {row["qid"]: row for row in swebench.load_rows()}
    run1 = {
        product: {
            row["qid"]: row
            for row in (json.loads(line) for line in (RUN1 / f"{product}.jsonl").read_text().splitlines())
            if row["status"] == "OK"
        }
        for product in ("graphify", "codegraph")
    }
    output: dict[str, Any] = {"levers": {}}
    for lever in ("A", "B"):
        cells = [record for record in records if record["status"] == "OK" and lever in record["levers"]]
        per_instance = []
        for record in cells:
            pair = record["levers"][lever]
            base = pair["raw"]["baseline"]
            changed = pair["raw"]["lever"]
            qid = record["qid"]
            per_instance.append(
                {
                    "qid": qid,
                    "repo": rows[qid]["corpus_id"],
                    "name_hint": not manifest["instances"][qid]["no_name_hint"],
                    "gold": record["gold"],
                    "baseline_rank": base[-1]["gold_rank"],
                    "lever_rank": changed[-1]["gold_rank"],
                    "baseline_rr": base[-1]["rr"],
                    "lever_rr": changed[-1]["rr"],
                    "baseline_tokens": base[-1]["estimated_tokens"],
                    "lever_tokens": changed[-1]["estimated_tokens"],
                    "token_ratio": changed[-1]["estimated_tokens"] / base[-1]["estimated_tokens"],
                    "baseline_truncated": [row["truncated"] for row in base],
                    "lever_truncated": [row["truncated"] for row in changed],
                    "baseline_median_ms": statistics.median(row["latency_ms"] for row in base),
                    "lever_median_ms": statistics.median(row["latency_ms"] for row in changed),
                    "candidate_recovered": bool(changed[-1]["capture"].get("gold_in_candidates"))
                    and not bool(
                        changed[-1]["capture"].get(
                            "gold_baseline_candidate", changed[-1]["capture"].get("gold_in_candidates")
                        )
                    ),
                    "added_paths": changed[-1]["capture"].get("added_paths", []),
                    "removed_paths": changed[-1]["capture"].get("removed_paths", []),
                    "rank1_pinned": changed[-1]["capture"].get("rank1_pinned"),
                    "artifact_delta": pair["artifact_delta"],
                    "evidence_delta_nonzero": {
                        name: {key: value for key, value in deltas.items() if value}
                        for name, deltas in pair["evidence_delta"].items()
                    },
                }
            )

        baseline_found = [
            row for row in per_instance if row["baseline_rank"] is not None and row["baseline_rank"] <= 10
        ]
        name_hint = [row for row in per_instance if row["name_hint"]]
        no_name = [row for row in per_instance if not row["name_hint"]]

        def mrr(items: list[dict[str, Any]], side: str) -> float | None:
            return statistics.mean(float(row[f"{side}_rr"]) for row in items) if items else None

        pooled = {
            "n": len(per_instance),
            "baseline_mrr10": mrr(per_instance, "baseline"),
            "lever_mrr10": mrr(per_instance, "lever"),
            "baseline_recall10": statistics.mean(
                float(row["baseline_rank"] is not None and row["baseline_rank"] <= 10) for row in per_instance
            ),
            "lever_recall10": statistics.mean(
                float(row["lever_rank"] is not None and row["lever_rank"] <= 10) for row in per_instance
            ),
            "baseline_mrr_found": mrr(baseline_found, "baseline"),
            "lever_mrr_found": mrr(baseline_found, "lever"),
            "name_hint_n": len(name_hint),
            "baseline_name_hint_mrr": mrr(name_hint, "baseline"),
            "lever_name_hint_mrr": mrr(name_hint, "lever"),
            "no_name_n": len(no_name),
            "baseline_no_name_mrr": mrr(no_name, "baseline"),
            "lever_no_name_mrr": mrr(no_name, "lever"),
            "baseline_median_latency_ms": statistics.median(
                row["latency_ms"] for record in cells for row in record["levers"][lever]["raw"]["baseline"]
            ),
            "lever_median_latency_ms": statistics.median(
                row["latency_ms"] for record in cells for row in record["levers"][lever]["raw"]["lever"]
            ),
            "candidate_recovered_n": sum(row["candidate_recovered"] for row in per_instance),
        }
        per_repo = {}
        for repo in sorted({row["repo"] for row in per_instance}):
            subset = [row for row in per_instance if row["repo"] == repo]
            per_repo[repo] = {
                "n": len(subset),
                "baseline_mrr10": mrr(subset, "baseline"),
                "lever_mrr10": mrr(subset, "lever"),
            }
        deterministic = all(
            [row["top10"] for row in record["levers"][lever]["raw"][side]]
            == [record["levers"][lever]["raw"][side][0]["top10"]] * REPS
            for record in cells
            for side in ("baseline", "lever")
        )
        # Post-hoc gate correction (2026-12-28): the gate as first written demanded
        # that the audit event log gain no pages. Every query appends audit events, so
        # the baseline fails it too (35/35) -- it measured the query, not the lever.
        # The pre-registered requirement is "0 artifact bytes", and artifact_delta is
        # that measure. The event-log growth stays recorded per instance for audit.
        no_new_bytes = all(row["artifact_delta"]["lever"] == 0 for row in per_instance)
        if lever == "A":
            gates = {
                "candidate_value_pass": pooled["candidate_recovered_n"] >= 1
                and pooled["lever_recall10"] > pooled["baseline_recall10"],
                "no_recall_regression_pass": all(
                    not (
                        row["baseline_rank"] is not None
                        and row["baseline_rank"] <= 10
                        and not (row["lever_rank"] is not None and row["lever_rank"] <= 10)
                    )
                    for row in per_instance
                ),
                "no_truncation_pass": all(not any(row["lever_truncated"]) for row in per_instance),
                "token_pass": all(row["token_ratio"] <= 1.05 for row in per_instance),
                "zero_new_bytes_pass": no_new_bytes,
                "deterministic_pass": deterministic,
            }
        else:
            gates = {
                "quality_pass": pooled["lever_mrr10"] > pooled["baseline_mrr10"]
                and pooled["lever_mrr_found"] >= pooled["baseline_mrr_found"],
                "rank1_gold_guard_pass": all(
                    row["baseline_rank"] != 1 or row["lever_rank"] == 1 for row in per_instance
                ),
                "name_hint_pass": pooled["lever_name_hint_mrr"] >= pooled["baseline_name_hint_mrr"],
                "same_candidates_tokens_pass": all(
                    row["lever_tokens"] == row["baseline_tokens"] for row in per_instance
                )
                and all(
                    record["levers"][lever]["raw"]["baseline"][-1]["files"]
                    == sorted(
                        record["levers"][lever]["raw"]["lever"][-1]["files"],
                        key=record["levers"][lever]["raw"]["baseline"][-1]["files"].index,
                    )
                    for record in cells
                ),
                "zero_new_bytes_pass": no_new_bytes,
                "deterministic_pass": deterministic,
            }
        paired_ids = sorted(set(run1["graphify"]) & set(run1["codegraph"]) & {row["qid"] for row in per_instance})
        opponents = {}
        for opponent in ("graphify", "codegraph"):
            lever_values = []
            opponent_values = []
            for qid in paired_ids:
                cell = next(row for row in per_instance if row["qid"] == qid)
                lever_values.append(float(cell["lever_rr"]))
                gold = cell["gold"]
                ranked = run1[opponent][qid]["ranked"][:10]
                opponent_values.append(1.0 / (ranked.index(gold) + 1) if gold in ranked else 0.0)
            opponents[opponent] = {
                "paired_n": len(paired_ids),
                "lever_mrr10": statistics.mean(lever_values),
                "opponent_mrr10": statistics.mean(opponent_values),
                "cliffs_delta": stats.effect_size_cliffs_delta(lever_values, opponent_values),
                "wilcoxon": stats.paired_wilcoxon(lever_values, opponent_values).__dict__,
            }
        output["levers"][lever] = {
            "pooled": pooled,
            "gates": gates,
            "verdict": "GATES_PASS" if all(gates.values()) else "KILLED",
            "failed_gates": [name for name, passed in gates.items() if not passed],
            "per_instance": per_instance,
            "per_repo": per_repo,
            "run1_opponents": opponents,
        }
    output["instrument"] = {
        "prereg_sha256": sha256(PREREG),
        "prereg_mtime_utc": datetime.fromtimestamp(PREREG.stat().st_mtime, UTC).isoformat(),
        "runner_sha256": sha256(Path(__file__)),
        "source_sha256": sha256(REPO / "src/know_your_context/retrieval_levers.py"),
        "segment_sha256": sha256(swebench.SEGMENT_JSONL),
        "run2_kyc_sha256": sha256(RUN2),
        "reps": REPS,
        "window": "serial, warm, interleaved AB/BA, separate store per lever and variant",
    }
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qid", action="append", help="smoke/debug subset; final summary requires all 36")
    args = parser.parse_args()
    manifest = json.loads((REPO / "bench/institutional/results/swebench-run1/manifest.json").read_text())
    qids = sorted(manifest["instances"])
    selected = set(args.qid or qids)
    if not selected <= set(qids):
        raise SystemExit(f"outside frozen sample: {sorted(selected - set(qids))}")
    run2 = {row["qid"]: row for row in (json.loads(line) for line in RUN2.read_text().splitlines())}
    INSTANCES.mkdir(parents=True, exist_ok=True)
    ingest_log = ROOT / "results" / "ingest.jsonl"
    for qid in qids:
        if qid not in selected:
            continue
        out = INSTANCES / f"{qid}.json"
        if out.exists():
            print(json.dumps({"qid": qid, "status": "resumed"}), flush=True)
            continue
        ingest = build_store(qid)
        with ingest_log.open("a") as handle:
            handle.write(json.dumps(ingest, sort_keys=True) + "\n")
        if ingest["status"] != "OK":
            record = {"qid": qid, "status": ingest["status"], "detail": ingest.get("detail"), "ingest": ingest}
            out.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
            print(json.dumps({"qid": qid, "status": ingest["status"], "detail": ingest.get("detail")}), flush=True)
            continue
        gold = next(row["gold_files"][0] for row in swebench.load_rows() if row["qid"] == qid)
        record: dict[str, Any] = {"qid": qid, "status": "OK", "gold": gold, "ingest": ingest, "levers": {}}
        try:
            for lever in ("A", "B"):
                pair = measure_pair(qid, lever)
                baseline_top10 = pair["raw"]["baseline"][-1]["top10"]
                fidelity = baseline_top10 == run2[qid]["ranked"][:10]
                pair["baseline_run2_fidelity"] = fidelity
                if not fidelity:
                    raise RuntimeError(
                        f"baseline does not reproduce run2 top10: {qid}: {baseline_top10} != {run2[qid]['ranked'][:10]}"
                    )
                record["levers"][lever] = pair
        except Exception as exc:
            record["status"] = "ERROR"
            record["detail"] = f"{type(exc).__name__}: {exc}"[:1000]
        out.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
        print(
            json.dumps(
                {
                    "qid": qid,
                    "status": record["status"],
                    "A_rank": record.get("levers", {})
                    .get("A", {})
                    .get("raw", {})
                    .get("lever", [{}])[-1]
                    .get("gold_rank"),
                    "B_rank": record.get("levers", {})
                    .get("B", {})
                    .get("raw", {})
                    .get("lever", [{}])[-1]
                    .get("gold_rank"),
                }
            ),
            flush=True,
        )
    records = [
        json.loads((INSTANCES / f"{qid}.json").read_text()) for qid in qids if (INSTANCES / f"{qid}.json").exists()
    ]
    if len(records) == 36:
        summary = summarize(records)
        out = ROOT / "results" / "summary.json"
        out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
        print(
            json.dumps(
                {"summary": str(out), "verdicts": {lever: data["verdict"] for lever, data in summary["levers"].items()}}
            )
        )


if __name__ == "__main__":
    main()
