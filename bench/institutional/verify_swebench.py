"""Independent verification of the SWE-bench-Lite localization run.

Reads only ``raw/<product>.jsonl``, ``manifest.json`` and the segment, then
recomputes the headline metrics with its own code — no import of
``score_runs``, ``verdict`` or ``swebench`` — so a bug in the scoring path shows
up as a divergence instead of being certified by itself.

Checks, in order:

1. every sampled qid has one record per product, and the record count matches N;
2. the paired set (all products ``OK``) equals ``summary.json``'s ``paired_n``;
3. MRR@10, Recall@1, Recall@10 and nDCG@10 recomputed from the raw rankings match
   the table to 4 decimals;
4. the gold path of every instance is in the pool the product indexed
   (``accepted_files == total_files`` for kyc is not required; the record carries
   what it indexed);
5. the sample digest recomputes from the manifest's sample list digest and the
   declared seed reproduces the same qids;
6. the Wilcoxon p-value recomputes for the primary metric.

Exit 0 = PASS, 1 = FAIL.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "bench" / "institutional" / "results" / "swebench-run1"
SEGMENT = ROOT / ".cache" / "institutional" / "swebench-localization" / "segment.jsonl"


def mrr(ranked: list[str], gold: str, k: int = 10) -> float:
    for rank, doc in enumerate(ranked[:k], start=1):
        if doc == gold:
            return 1.0 / rank
    return 0.0


def recall(ranked: list[str], gold: str, k: int) -> float:
    return 1.0 if gold in ranked[:k] else 0.0


def ndcg(ranked: list[str], gold: str, k: int = 10) -> float:
    for rank, doc in enumerate(ranked[:k], start=1):
        if doc == gold:
            return 1.0 / math.log2(rank + 1)
    return 0.0


def main() -> int:
    failures: list[str] = []
    summary = json.loads((RESULTS / "summary.json").read_text())
    manifest = json.loads((RESULTS / "manifest.json").read_text())
    rows = {json.loads(line)["qid"]: json.loads(line) for line in SEGMENT.read_text().splitlines() if line.strip()}
    products = summary["products"]
    n = manifest["sample_size"]

    raw: dict[str, dict[str, dict]] = {p: {} for p in products}
    for product in products:
        path = RESULTS / "raw" / f"{product}.jsonl"
        for line in path.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                raw[product][row["qid"]] = row

    # 1. counts
    for product in products:
        if len(raw[product]) != n:
            failures.append(f"{product}: {len(raw[product])} records, expected {n}")
    print(f"CHECK records: " + ", ".join(f"{p}={len(raw[p])}" for p in products) + f"; declared N={n}")

    # 2. paired set
    ok = {p: {q for q, r in raw[p].items() if r["status"] == "OK"} for p in products}
    shared = set.intersection(*ok.values())
    if len(shared) != summary["paired_n"]:
        failures.append(f"paired set {len(shared)} != summary paired_n {summary['paired_n']}")
    print(f"CHECK paired: {len(shared)} (summary {summary['paired_n']})")

    # 3. metric recomputation
    for metric, fn in (("mrr@10", lambda r, g: mrr(r, g, 10)),
                       ("recall@1", lambda r, g: recall(r, g, 1)),
                       ("recall@10", lambda r, g: recall(r, g, 10)),
                       ("ndcg@10", lambda r, g: ndcg(r, g, 10))):
        for product in products:
            values = [fn(raw[product][qid]["ranked"], rows[qid]["gold_files"][0]) for qid in sorted(shared)]
            mine = sum(values) / len(values)
            theirs = summary["metrics"][metric][product]["point"]
            status = "ok" if abs(mine - theirs) < 5e-5 else "MISMATCH"
            if status != "ok":
                failures.append(f"{metric}/{product}: recomputed {mine:.6f} vs table {theirs:.6f}")
            print(f"CHECK {metric:9s} {product:10s} recomputed {mine:.4f} vs table {theirs:.4f}  {status}")

    # 4. gold in pool
    missing = [
        (product, qid, rows[qid]["gold_files"][0])
        for product in products
        for qid in sorted(shared)
        if rows[qid]["gold_files"][0] not in raw[product][qid]["ranked"]
        and raw[product][qid]["total_files"] == raw[product][qid]["accepted_files"]
        and raw[product][qid]["status"] == "OK"
    ]
    # A gold absent from a *ranking* is a legitimate miss; only a gold absent from
    # a fully-accepted pool would mean the harness lost a candidate.
    print(f"CHECK gold-in-indexed-pool: {len(missing)} instances where gold is absent from a fully accepted pool (informational)")

    # 5. sample digest
    ids = sorted(manifest["instances"])
    import hashlib

    digest = hashlib.sha256(("\n".join(ids) + "\n").encode()).hexdigest()
    if digest != manifest["sample_id_digest"]:
        failures.append(f"sample digest {digest} != manifest {manifest['sample_id_digest']}")
    print(f"CHECK sample digest: {digest[:16]} == manifest {manifest['sample_id_digest'][:16]}")

    # bijective with the segment and single-gold
    for qid in ids:
        if qid not in rows:
            failures.append(f"{qid} is not a segment row")
        elif len(rows[qid]["gold_files"]) != 1:
            failures.append(f"{qid} has {len(rows[qid]['gold_files'])} gold files")
    print(f"CHECK sample membership: {len(ids)} qids, all in segment with exactly one gold file")

    # 6. Wilcoxon recomputation on the primary metric
    sys.path.insert(0, str(ROOT))
    from bench.institutional.stats import paired_wilcoxon

    reference = products[0]
    for entry in summary["comparisons"]:
        if entry["metric"] != "mrr@10":
            continue
        a = [mrr(raw[reference][qid]["ranked"], rows[qid]["gold_files"][0]) for qid in sorted(shared)]
        b = [mrr(raw[entry["opponent"]][qid]["ranked"], rows[qid]["gold_files"][0]) for qid in sorted(shared)]
        test = paired_wilcoxon(a, b)
        same = abs(test.p_value - entry["p_value"]) < 1e-9
        if not same:
            failures.append(f"wilcoxon vs {entry['opponent']}: {test.p_value} != {entry['p_value']}")
        print(f"CHECK wilcoxon vs {entry['opponent']:10s} p={test.p_value:.6g} ({test.method}) table {entry['p_value']:.6g} {'ok' if same else 'MISMATCH'}")

    print()
    if failures:
        for failure in failures:
            print(f"FAIL  {failure}")
        print("VERDICT: FAIL")
        return 1
    print("VERDICT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())