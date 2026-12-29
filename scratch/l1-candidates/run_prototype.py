"""Paired baseline/direct-neighbour measurement on the four declared misses."""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import statistics
import sys
import time
from pathlib import Path
from typing import Any

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "bench" / "institutional"))

from bench.institutional import swebench  # noqa: E402
from build_stores import QIDS, ROOT, WORK  # noqa: E402
from candidate_proto import augment_with_direct_neighbours  # noqa: E402
from diagnose import Mapper, physical_bytes  # noqa: E402

from know_your_context.contracts import QueryRequest  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.retrieval import query_terms  # noqa: E402
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402

AB_ROOT = ROOT / "ab-work"
REPS = 3


def artifact_bytes(root: Path) -> int:
    total = (root / "kyc.sqlite3").stat().st_size
    projection = root / "projection"
    return total + sum(path.stat().st_size for path in projection.rglob("*") if path.is_file())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Context:
    def __init__(self, qid: str, variant: str) -> None:
        self.qid = qid
        self.variant = variant
        self.row = next(row for row in swebench.load_rows() if row["qid"] == qid)
        self.gold = self.row["gold_files"][0]
        self.root = AB_ROOT / qid / variant
        self.root.mkdir(parents=True, exist_ok=True)
        source = WORK / qid
        shutil.copy2(source / "kyc.sqlite3", self.root / "kyc.sqlite3")
        shutil.copytree(source / "projection", self.root / "projection", dirs_exist_ok=True)
        docs, _ = swebench.tree_docs(Path(self.row["repo_path"]))
        self.file_map = {doc.doc_id: doc.doc_id for doc in docs}
        self.store = EventStore(self.root / "kyc.sqlite3")
        self.svc = KnowledgeService(
            self.store, GraphProjector(self.store, output_root=self.root / "projection")
        )
        self.snapshot = self.svc._snapshot(self.store.knowledge_high_watermark())
        self.mapper = Mapper(self.root / "kyc.sqlite3", self.file_map)
        self.node_file = {
            node_id: path
            for node_id, node in self.snapshot.nodes.items()
            if (path := self.mapper.path(node_id, node.get("label"))) is not None
        }
        self.representatives = {
            path: min(node_id for node_id, node_path in self.node_file.items() if node_path == path)
            for path in set(self.node_file.values())
        }
        self.adjacency = self._file_adjacency()
        self.capture: dict[str, Any] = {}
        self.original = KnowledgeService._ordered_candidates
        self.request = QueryRequest(
            purpose=self.row["query"][:512], token_budget=8192, max_nodes=128
        )

    def _file_adjacency(self) -> dict[str, set[str]]:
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

    def _neighbour_ordered(self, snapshot, root_node_id, candidate_ids, request):
        self.original(snapshot, root_node_id, candidate_ids, request)
        terms = query_terms(request.purpose)
        for tag in request.context_tags:
            terms.extend(query_terms(tag))
        hits = list(snapshot.index.rank(terms))
        augmented, candidates, added = augment_with_direct_neighbours(
            ranked_hits=hits,
            candidate_ids=candidate_ids,
            node_file=self.node_file,
            representatives=self.representatives,
            adjacency=self.adjacency,
        )
        candidate_ids.clear()
        candidate_ids.update(candidates)
        names, modules = KnowledgeService._import_evidence(request)
        ranked_ids = {hit.node_id for hit in augmented}
        unranked = [node_id for node_id in candidates if node_id not in ranked_ids]
        unranked.sort(
            key=lambda node_id: KnowledgeService._candidate_sort_key(
                snapshot.nodes.get(node_id, {}), names, modules
            )
        )
        candidate_files = {self.node_file[nid] for nid in candidates if nid in self.node_file}
        self.capture = {
            "candidate_nodes": len(candidates),
            "candidate_files": len(candidate_files),
            "gold_in_candidates": self.gold in candidate_files,
            "added_files": len(added),
            "added_paths": sorted(added),
            "gold_added": self.gold in added,
        }
        return KnowledgeService._aggregate_candidates(
            augmented, candidates, snapshot.nodes, unranked
        )

    def query(self) -> dict[str, Any]:
        selected = self._neighbour_ordered if self.variant == "neighbour" else self.original
        KnowledgeService._ordered_candidates = staticmethod(selected)
        started = time.monotonic()
        try:
            response = self.svc.query(self.request)
        finally:
            KnowledgeService._ordered_candidates = staticmethod(self.original)
        elapsed_ms = (time.monotonic() - started) * 1000.0
        files: list[str] = []
        for item in response.results:
            path = self.mapper.path(item.node_id, item.summary)
            if path and path not in files:
                files.append(path)
        rank = files.index(self.gold) + 1 if self.gold in files else None
        return {
            "latency_ms": elapsed_ms,
            "estimated_tokens": response.estimated_tokens,
            "truncated": response.truncated,
            "results_nodes": len(response.results),
            "collapsed_files": len(files),
            "gold_rank": rank,
            "recall10": float(rank is not None and rank <= 10),
            "rr": 1.0 / rank if rank is not None and rank <= 10 else 0.0,
            "top10": files[:10],
            "capture": dict(self.capture),
        }

    def evidence_bytes(self) -> dict[str, int]:
        with sqlite3.connect(f"file:{self.root / 'kyc.sqlite3'}?mode=ro", uri=True) as conn:
            return physical_bytes(conn)

    def close(self) -> None:
        KnowledgeService._ordered_candidates = staticmethod(self.original)
        self.store.close()


def measure(qid: str, run2_top10: list[str]) -> dict[str, Any]:
    baseline = Context(qid, "baseline")
    neighbour = Context(qid, "neighbour")
    contexts = {"baseline": baseline, "neighbour": neighbour}
    artifact_before = {name: artifact_bytes(ctx.root) for name, ctx in contexts.items()}
    evidence_before = {name: ctx.evidence_bytes() for name, ctx in contexts.items()}
    try:
        for ctx in contexts.values():
            ctx.query()  # warm read, excluded
        records: dict[str, list[dict[str, Any]]] = {"baseline": [], "neighbour": []}
        for rep in range(REPS):
            order = ("baseline", "neighbour") if rep % 2 == 0 else ("neighbour", "baseline")
            for name in order:
                record = contexts[name].query()
                record["rep"] = rep + 1
                records[name].append(record)
        fidelity = [item["top10"] for item in records["baseline"]] == [run2_top10] * REPS
        if not fidelity:
            raise SystemExit(f"baseline does not reproduce run2 top10: {qid}")
        evidence_after = {name: ctx.evidence_bytes() for name, ctx in contexts.items()}
        artifact_after = {name: artifact_bytes(ctx.root) for name, ctx in contexts.items()}
        summaries = {
            name: {
                "latency_ms": [item["latency_ms"] for item in items],
                "median_latency_ms": statistics.median(item["latency_ms"] for item in items),
                "estimated_tokens": [item["estimated_tokens"] for item in items],
                "recall10": [item["recall10"] for item in items],
                "rr": [item["rr"] for item in items],
                "gold_rank": [item["gold_rank"] for item in items],
                "truncated": [item["truncated"] for item in items],
                "results_nodes": [item["results_nodes"] for item in items],
                "collapsed_files": [item["collapsed_files"] for item in items],
                "top10": items[-1]["top10"],
                "capture": items[-1]["capture"],
            }
            for name, items in records.items()
        }
        return {
            "qid": qid,
            "gold": baseline.gold,
            "baseline_run2_fidelity": fidelity,
            "reps": REPS,
            "raw": records,
            "variants": summaries,
            "artifact_bytes_before": artifact_before,
            "artifact_bytes_after": artifact_after,
            "artifact_delta": {
                name: artifact_after[name] - artifact_before[name] for name in contexts
            },
            "evidence_bytes_before": evidence_before,
            "evidence_bytes_after": evidence_after,
            "evidence_delta": {
                name: {
                    key: evidence_after[name][key] - evidence_before[name][key]
                    for key in evidence_before[name]
                }
                for name in contexts
            },
        }
    finally:
        neighbour.close()
        baseline.close()


def main() -> None:
    run2 = {
        row["qid"]: row["ranked"]
        for row in (
            json.loads(line)
            for line in (REPO / "bench/institutional/results/swebench-run2/raw/kyc.jsonl").read_text().splitlines()
        )
    }
    diagnostics = {
        row["qid"]: row
        for row in (
            json.loads(line)
            for line in (ROOT / "results/diagnostics.jsonl").read_text().splitlines()
        )
    }
    instances = []
    for qid in QIDS:
        record = measure(qid, run2[qid])
        record["baseline_gold_in_candidates"] = diagnostics[qid]["gold_in_candidates"]
        record["candidate_recovered"] = (
            not diagnostics[qid]["gold_in_candidates"]
            and bool(record["variants"]["neighbour"]["capture"]["gold_in_candidates"])
        )
        instances.append(record)
        print(json.dumps({
            "qid": qid,
            "candidate_recovered": record["candidate_recovered"],
            "baseline_r10": record["variants"]["baseline"]["recall10"],
            "neighbour_r10": record["variants"]["neighbour"]["recall10"],
            "baseline_rank": record["variants"]["baseline"]["gold_rank"],
            "neighbour_rank": record["variants"]["neighbour"]["gold_rank"],
            "baseline_median_ms": record["variants"]["baseline"]["median_latency_ms"],
            "neighbour_median_ms": record["variants"]["neighbour"]["median_latency_ms"],
            "baseline_tokens": record["variants"]["baseline"]["estimated_tokens"],
            "neighbour_tokens": record["variants"]["neighbour"]["estimated_tokens"],
            "artifact_delta": record["artifact_delta"],
        }), flush=True)

    summary: dict[str, Any] = {"instances": instances}
    for variant in ("baseline", "neighbour"):
        summary[variant] = {
            "recall10": statistics.mean(
                item["variants"][variant]["recall10"][-1] for item in instances
            ),
            "mrr10": statistics.mean(item["variants"][variant]["rr"][-1] for item in instances),
            "mean_tokens": statistics.mean(
                item["variants"][variant]["estimated_tokens"][-1] for item in instances
            ),
            "median_latency_ms": statistics.median(
                latency
                for item in instances
                for latency in item["variants"][variant]["latency_ms"]
            ),
            "latency_ms": [
                latency
                for item in instances
                for latency in item["variants"][variant]["latency_ms"]
            ],
            "artifact_delta_bytes": sum(
                item["artifact_delta"][variant] for item in instances
            ),
        }
    summary["candidate_recovered_n"] = sum(item["candidate_recovered"] for item in instances)
    summary["genuinely_absent_n"] = sum(not item["baseline_gold_in_candidates"] for item in instances)
    summary["top10_gained_n"] = sum(
        item["variants"]["baseline"]["recall10"][-1] == 0
        and item["variants"]["neighbour"]["recall10"][-1] == 1
        for item in instances
    )
    summary["top10_lost_n"] = sum(
        item["variants"]["baseline"]["recall10"][-1] == 1
        and item["variants"]["neighbour"]["recall10"][-1] == 0
        for item in instances
    )
    summary["existing_candidate_rank_regressions_n"] = sum(
        item["baseline_gold_in_candidates"]
        and item["variants"]["neighbour"]["gold_rank"][-1]
        > item["variants"]["baseline"]["gold_rank"][-1]
        for item in instances
    )
    token_ratio = summary["neighbour"]["mean_tokens"] / summary["baseline"]["mean_tokens"]
    latency_ratio = (
        summary["neighbour"]["median_latency_ms"] / summary["baseline"]["median_latency_ms"]
    )
    no_new_evidence = all(
        item["evidence_delta"]["neighbour"][key] == 0
        for item in instances
        for key in ("paths_total", "graph_edges_total", "symbols_table")
    )
    summary["quality_gate"] = {
        "candidate_recovery_pass": summary["candidate_recovered_n"]
        == summary["genuinely_absent_n"],
        "recall_pass": summary["neighbour"]["recall10"] >= 0.5,
        "no_top10_loss_pass": summary["top10_lost_n"] == 0,
        "zero_new_evidence_bytes_pass": no_new_evidence,
        "no_truncation_pass": all(
            not truncated
            for item in instances
            for truncated in item["variants"]["neighbour"]["truncated"]
        ),
        "token_ratio": token_ratio,
        "token_pass": token_ratio <= 1.25,
        "latency_ratio": latency_ratio,
        "latency_pass": latency_ratio <= 2.0,
    }
    failed = [
        key
        for key, value in summary["quality_gate"].items()
        if key.endswith("_pass") and not value
    ]
    summary["quality_gate"]["verdict"] = "PASS" if not failed else "KILLED: " + ",".join(failed)
    summary["instrument"] = {
        "python": sys.version,
        "git_head": "4064f32e9e79abe3ca0e9195f4373511894faf60",
        "candidate_proto_sha256": sha256(ROOT / "candidate_proto.py"),
        "runner_sha256": sha256(ROOT / "run_prototype.py"),
        "diagnose_sha256": sha256(ROOT / "diagnose.py"),
        "build_stores_sha256": sha256(ROOT / "build_stores.py"),
        "decisions_sha256": sha256(ROOT / "decisions.md"),
        "run2_raw_sha256": sha256(
            REPO / "bench/institutional/results/swebench-run2/raw/kyc.jsonl"
        ),
        "segment_sha256": sha256(
            REPO / ".cache/institutional/swebench-localization/segment.jsonl"
        ),
        "reps_per_variant": REPS,
        "window": "serial, warm, interleaved AB/BA",
    }
    out = ROOT / "results/prototype.json"
    out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "candidate_recovered_n": summary["candidate_recovered_n"],
        "genuinely_absent_n": summary["genuinely_absent_n"],
        "baseline": {k: v for k, v in summary["baseline"].items() if k != "latency_ms"},
        "neighbour": {k: v for k, v in summary["neighbour"].items() if k != "latency_ms"},
        "top10_gained_n": summary["top10_gained_n"],
        "top10_lost_n": summary["top10_lost_n"],
        "existing_candidate_rank_regressions_n": summary["existing_candidate_rank_regressions_n"],
        "quality_gate": summary["quality_gate"],
        "output": str(out),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
