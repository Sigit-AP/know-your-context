"""Cheapest-channel prototype for K-2. Throwaway, scratch-only.

The prototype reranks only the files KYC already returned in its top-10, so it
cannot manufacture recall. It measures four source-derived channel views
separately and applies one fixed evidence rule: preserve baseline order unless
a file has issue-token evidence, then order by number of shared tokens, with
baseline rank as the deterministic tie break.
"""

from __future__ import annotations

import json
import statistics
import time
from pathlib import Path

import evidence

REPO = Path("/root/know-your-context")
SEGMENT = REPO / ".cache/institutional/swebench-localization/segment.jsonl"
RAW = REPO / "bench/institutional/results/swebench-run1/raw/kyc.jsonl"
MANIFEST = REPO / "bench/institutional/results/swebench-run1/manifest.json"
RESULTS = Path(__file__).resolve().parent / "results"
SMALL = ("pallets__flask", "psf__requests", "mwaskom__seaborn", "pydata__xarray")
QUERY_PREFIX = 512
CHANNELS = ("doc1", "signature", "name_stem", "path_tokens")


def rerank_rrf(
    ranked: list[str],
    channel_text: dict[str, str],
    query: str,
    views: dict[str, dict[str, str]] | None = None,
) -> list[str]:
    """Fixed evidence gate over an existing top-10; never adds a candidate.

    Name kept for the pre-written test call site; the mechanism is a lexical
    evidence gate, not reciprocal-rank fusion.
    """
    if len(ranked) > 10:
        raise ValueError("prototype only reranks KYC's existing top-10")
    issue = evidence.tokens(query)
    scored = []
    for baseline_rank, path in enumerate(ranked, start=1):
        text = channel_text.get(path, "")
        hits = issue & evidence.tokens(text)
        scored.append((path, len(hits), baseline_rank))
    ordered = sorted(scored, key=lambda row: (-row[1], row[2]))
    return [row[0] for row in ordered]


def rank_value(ranked: list[str], gold: str) -> tuple[int, float]:
    if gold in ranked:
        rank = ranked.index(gold) + 1
        return rank, 1.0 / rank
    return 0, 0.0


def _channel_text(path: str, tree: Path, channel: str) -> str:
    if channel == "path_tokens":
        return " ".join(Path(path).with_suffix("").parts)
    source = tree / path
    code = source.read_text(encoding="utf-8", errors="replace")
    view = evidence.file_views(code, path)
    if channel == "name_stem":
        return " ".join([view["symbol_names"], Path(path).stem])
    return view[channel]


def main() -> int:
    manifest = json.loads(MANIFEST.read_text())
    sample = set(manifest["instances"])
    rows = [json.loads(line) for line in SEGMENT.read_text().splitlines() if line.strip()]
    by_qid = {row["qid"]: row for row in rows if row["qid"] in sample}
    qids = sorted(q for q in by_qid if q.startswith(SMALL))
    raw = {}
    for line in RAW.read_text().splitlines():
        if line.strip():
            row = json.loads(line)
            raw[row["qid"]] = row

    records = []
    prepared = {}
    for qid in qids:
        segment = by_qid[qid]
        gold = segment["gold_files"][0]
        tree = Path(segment["repo_path"])
        ranked = list(raw[qid]["ranked"])[:10]
        query = segment["query"][:QUERY_PREFIX]
        texts_by_channel = {
            channel: {path: _channel_text(path, tree, channel) for path in ranked} for channel in CHANNELS
        }
        prepared[qid] = {"ranked": ranked, "texts_by_channel": texts_by_channel, "query": query}
        record = evidence.instance_evidence(qid, query, gold, tree, ranked)
        record["baseline_rank"] = record["gold_rank"]
        record["channels"] = {}
        for channel in CHANNELS:
            texts = texts_by_channel[channel]
            reranked = rerank_rrf(ranked, texts, query)
            rank, rr = rank_value(reranked, gold)
            record["channels"][channel] = {
                "rank": rank or None,
                "reciprocal_rank": rr,
                "ranked": reranked,
                "channel_text_chars": sum(len(texts[p]) for p in ranked),
            }
        records.append(record)

    found = [r for r in records if r["found"]]
    baseline_mrr = sum(rank_value(r["ranked"], r["gold"]["path"])[1] for r in records) / len(records)
    found_mrr = sum(rank_value(r["ranked"], r["gold"]["path"])[1] for r in found) / len(found)
    table = {}
    for channel in CHANNELS:
        mrr = sum(r["channels"][channel]["reciprocal_rank"] for r in records) / len(records)
        fmrr = sum(r["channels"][channel]["reciprocal_rank"] for r in found) / len(found)
        table[channel] = {
            "mrr@10": round(mrr, 6),
            "mrr_delta": round(mrr - baseline_mrr, 6),
            "mrr_found": round(fmrr, 6),
            "mrr_found_delta": round(fmrr - found_mrr, 6),
            "found": sum(1 for r in records if r["channels"][channel]["rank"]),
            "found_delta": sum(1 for r in records if r["channels"][channel]["rank"]) - len(found),
            "changed_ranks": sum(1 for r in records if r["channels"][channel]["ranked"] != r["ranked"]),
            "mean_channel_chars": round(
                statistics.mean(r["channels"][channel]["channel_text_chars"] for r in records), 1
            ),
        }

    # In-process rerank cost: fixed scope, 200 repeats, no process or I/O noise
    # beyond reading the already-loaded strings.
    timing = {}
    for channel in CHANNELS:
        samples = []
        for _ in range(200):
            for qid in qids:
                item = prepared[qid]
                texts = item["texts_by_channel"][channel]
                started = time.perf_counter_ns()
                rerank_rrf(item["ranked"], texts, item["query"])
                samples.append((time.perf_counter_ns() - started) / 1e6)
        samples.sort()
        timing[channel] = {
            "median_ms": round(statistics.median(samples), 6),
            "p95_ms": round(samples[int(0.95 * (len(samples) - 1))], 6),
            "max_ms": round(samples[-1], 6),
            "samples": len(samples),
        }

    result = {
        "scope": {
            "qids": qids,
            "n": len(qids),
            "found_qids": [r["qid"] for r in found],
            "found_n": len(found),
            "baseline_mrr@10": round(baseline_mrr, 6),
            "baseline_mrr_found": round(found_mrr, 6),
            "segment_sha256": "88b16689daaa2ee47b0aadee6de1e997454904d69d63b3d7e2a270a997a69057",
            "raw_kyc_sha256": "a7918249cb9116daee28ee3ac74f5fae156f46b5b883c5ab4fbc0995c2feb86a",
        },
        "channels": table,
        "timing": timing,
        "model_tokens": 0,
        "records": records,
    }
    results_dir = Path(__file__).resolve().parent / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "prototype.json").write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    evidence.write_json(results_dir / "evidence.json", {"scope": result["scope"], "records": records})
    print(json.dumps({k: result[k] for k in ("scope", "channels", "timing", "model_tokens")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
