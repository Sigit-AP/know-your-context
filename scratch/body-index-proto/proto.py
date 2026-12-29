"""Throwaway prototype: how much would a body-text channel buy on RepoBench?

Not product code. Lives outside ``src/`` on purpose: it measures a proposed
capability, it does not add one.

Same pre-registered 500-query sample (seed 20261129, id digest fb91791e…) and
the same per-query candidate pools the institutional run materialised. Ranked
lists are produced with SQLite FTS5/BM25 — the engine the product already uses —
so no second retrieval stack is introduced to make the prototype look good.

Two families of ranking are measured:

``replace``  the lexical channel alone (current = the ranking the product actually
             returned in run 1; docstring/body = a pool indexed on that text only).
             An upper bound on what the text carries, with name/path removed.

``blend``    the change the product would actually make: the existing FTS columns
             gain one more column. Weights match ``retrieval_v2.lookup``
             (name 20, kind 5, path 1) plus ``w`` on the new text column, so
             ``sim_base`` (w=0) reproduces the current channel inside the
             simulation and the delta is the marginal contribution of the text.

    .venv/bin/python -W ignore scratch/body-index-proto/proto.py
"""

from __future__ import annotations

import ast
import json
import re
import sqlite3
import sys
import textwrap
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from bench.institutional import stats  # noqa: E402
from bench.institutional.metrics import (  # noqa: E402
    map_at_k,
    mrr_at_k,
    ndcg_at_k,
    recall_at_k,
)
from bench.institutional.runner import id_list_digest, sample_ids  # noqa: E402

SEGMENT = REPO_ROOT / ".cache" / "institutional" / "normalized" / "repobench-v1.1-python"
RUN = REPO_ROOT / "bench" / "institutional" / "results" / "repobench-run1"
OUT = Path(__file__).resolve().parent / "results"
QUERY_PREFIX_CHARS = 512
N = 500
SEED = 20261129
EXPECTED_DIGEST = "fb91791e711a421dceff06cc40b4802cbc4d71259df7083845c842c813a2d513"

TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
METRICS = {
    "mrr@10": lambda ranked, gold: mrr_at_k(ranked, gold, 10),
    "ndcg@10": lambda ranked, gold: ndcg_at_k(ranked, gold, 10),
    "recall@1": lambda ranked, gold: recall_at_k(ranked, gold, 1),
    "recall@10": lambda ranked, gold: recall_at_k(ranked, gold, 10),
    "map@10": lambda ranked, gold: map_at_k(ranked, gold, 10),
}


# ------------------------------------------------------------------ sample load
def load_sample() -> tuple[list[dict], list[str], dict[str, dict]]:
    rows = [json.loads(line) for line in (SEGMENT / "test.jsonl").open()]
    ids = sample_ids(rows, N, SEED)
    digest = id_list_digest(ids)
    if digest != EXPECTED_DIGEST:
        raise SystemExit(f"sample digest mismatch: {digest} != {EXPECTED_DIGEST}")
    print(f"sample n={len(ids)} digest={digest[:16]} OK", flush=True)
    by_qid = {row["qid"]: row for row in rows}
    needed = {doc for qid in ids for doc in by_qid[qid]["candidates"]}
    candidates: dict[str, dict] = {}
    with (SEGMENT / "candidates.jsonl").open() as handle:
        for line in handle:
            row = json.loads(line)
            if row["doc_id"] in needed:
                candidates[row["doc_id"]] = row
    print(f"candidate docs needed={len(needed)} found={len(candidates)}", flush=True)
    return [by_qid[qid] for qid in ids], ids, candidates


# ------------------------------------------------------------------ text views
def _parsed(code: str) -> ast.AST | None:
    try:
        return ast.parse(textwrap.dedent(code))
    except SyntaxError:
        return None


def _names_kinds(code: str, path: str) -> tuple[str, str]:
    """The symbol surface KYC extracts from a file: names and kinds."""
    names: list[str] = [Path(path).stem]
    kinds: list[str] = ["module"]
    tree = _parsed(code)
    if tree is not None:
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                names.append(node.name)
                kinds.append("function")
            elif isinstance(node, ast.ClassDef):
                names.append(node.name)
                kinds.append("class")
    return " ".join(names), " ".join(kinds)


def _docstring_text(code: str) -> str:
    """Signature lines + docstrings of every def/class in the snippet, nothing else."""
    tree = _parsed(code)
    if tree is None:
        return ""
    source = textwrap.dedent(code).splitlines()
    parts: list[str] = []
    module_doc = ast.get_docstring(tree, clean=False)
    if module_doc:
        parts.append(module_doc)
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        first_body = node.body[0].lineno if node.body else node.lineno
        head = "\n".join(source[node.lineno - 1 : max(node.lineno, first_body - 1)])
        parts.append(head)
        doc = ast.get_docstring(node, clean=False)
        if doc:
            parts.append(doc)
    return "\n".join(parts)


def _query_tokens(text: str) -> str:
    seen: list[str] = []
    for token in TOKEN.findall(text):
        if token not in seen:
            seen.append(token)
    return " OR ".join(f'"{token}"' for token in seen)


# --------------------------------------------------------------------- ranking
def rank_fts(rows: list[tuple[str, ...]], query: str) -> list[str]:
    """Rank by SQLite FTS5 bm25 over equally weighted columns."""
    match = _query_tokens(query)
    if not match:
        return [row[0] for row in rows]
    columns = len(rows[0]) - 1
    connection = sqlite3.connect(":memory:")
    try:
        spec = ", ".join(f"c{index}" for index in range(columns))
        connection.execute(f"CREATE VIRTUAL TABLE docs USING fts5({spec}, content='')")
        placeholders = ", ".join("?" for _ in range(columns))
        ids = [row[0] for row in rows]
        connection.executemany(
            f"INSERT INTO docs(rowid, {spec}) VALUES (?, {placeholders})",
            [(index + 1, *row[1:]) for index, row in enumerate(rows)],
        )
        ranked = connection.execute(
            f"SELECT rowid FROM docs WHERE docs MATCH ? ORDER BY bm25(docs), rowid LIMIT 10",
            (match,),
        ).fetchall()
        return [ids[row[0] - 1] for row in ranked]
    finally:
        connection.close()


def rank_blend(rows: list[tuple[str, str, str, str, str]], query: str, weights: tuple[float, ...]) -> list[str]:
    """Rank by FTS5 bm25 with column weights — the shape ``retrieval_v2`` uses."""
    match = _query_tokens(query)
    if not match:
        return [row[0] for row in rows]
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("CREATE VIRTUAL TABLE docs USING fts5(nm, kd, pth, extra, content='')")
        ids = [row[0] for row in rows]
        connection.executemany(
            "INSERT INTO docs(rowid, nm, kd, pth, extra) VALUES (?, ?, ?, ?, ?)",
            [(index + 1, *row[1:]) for index, row in enumerate(rows)],
        )
        call = "bm25(docs" + "".join(f", {weight}" for weight in weights) + ")"
        ranked = connection.execute(
            f"SELECT rowid FROM docs WHERE docs MATCH ? ORDER BY {call}, rowid LIMIT 10",
            (match,),
        ).fetchall()
        return [ids[row[0] - 1] for row in ranked]
    finally:
        connection.close()


# --------------------------------------------------------------------- scoring
def per_query_values(ranked_by_qid: dict[str, list[str]], gold: dict[str, tuple[str, ...]], qids: list[str]) -> dict:
    return {
        metric: [fn(ranked_by_qid[q], gold[q]) for q in qids]
        for metric, fn in METRICS.items()
    }


def summarise(values: dict[str, list[float]], qids: list[str], ranked_by_qid: dict[str, list[str]]) -> dict:
    out = {"n": len(qids), "empty": sum(1 for q in qids if not ranked_by_qid[q])}
    for metric, series in values.items():
        out[metric] = round(sum(series) / len(series), 4)
    return out


def compare(reference: list[float], variant: list[float]) -> dict:
    wilcoxon = stats.paired_wilcoxon(variant, reference)
    return {
        "cliffs_d": round(stats.effect_size_cliffs_delta(variant, reference), 4),
        "p": float(f"{wilcoxon.p_value:.3g}"),
        "n_pairs": wilcoxon.n,
        "delta_mean": round(sum(variant) / len(variant) - sum(reference) / len(reference), 4),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows, ids, candidates = load_sample()
    gold = {row["qid"]: tuple(row["gold_ids"]) for row in rows}

    current: dict[str, list[str]] = {}
    for line in (RUN / "raw" / "kyc.jsonl").open():
        record = json.loads(line)
        if record["status"] == "OK" and record["qid"] in gold:
            current[record["qid"]] = record["ranked"]

    # Amendment 1 of the published run: a query any product could not answer is
    # dropped from *every* cell, so the paired denominator is 484, not 500.
    excluded = set(json.loads((RUN / "summary.json").read_text())["excluded"])

    rankings: dict[str, dict[str, list[str]]] = {
        "current": current,
        "docstring": {},
        "body": {},
        "sim_base": {},
        "sim_docstring": {},
        "sim_body": {},
        "sim_body_w5": {},
    }
    per_query: list[dict] = []
    for index, row in enumerate(rows, 1):
        qid = row["qid"]
        docs = [(doc, candidates[doc]["code"], candidates[doc]["path"]) for doc in row["candidates"]]
        query = row["query"][:QUERY_PREFIX_CHARS]
        blend = []
        body_rows = []
        for doc, code, path in docs:
            name, kind = _names_kinds(code, path)
            blend.append((doc, name, kind, path, _docstring_text(code)))
            body_rows.append((doc, name, kind, path, code))
        rankings["docstring"][qid] = rank_fts(
            [(doc, _docstring_text(code)) for doc, code, _ in docs], query
        )
        rankings["body"][qid] = rank_fts([(doc, code) for doc, code, _ in docs], query)
        rankings["sim_base"][qid] = rank_blend(
            [(doc, nm, kd, path, "") for doc, nm, kd, path, _ in blend], query, (20, 5, 1, 0)
        )
        rankings["sim_docstring"][qid] = rank_blend(blend, query, (20, 5, 1, 1))
        rankings["sim_body"][qid] = rank_blend(body_rows, query, (20, 5, 1, 1))
        rankings["sim_body_w5"][qid] = rank_blend(body_rows, query, (20, 5, 1, 5))
        per_query.append(
            {
                "qid": qid,
                "pool": len(docs),
                "gold": list(gold[qid]),
                "current": current.get(qid, [])[:10],
                "docstring": rankings["docstring"][qid],
                "body": rankings["body"][qid],
                "sim_base": rankings["sim_base"][qid],
                "sim_docstring": rankings["sim_docstring"][qid],
                "sim_body": rankings["sim_body"][qid],
                "sim_body_w5": rankings["sim_body_w5"][qid],
            }
        )
        if index % 100 == 0:
            print(f"  scored {index}/{len(rows)}", flush=True)

    shared = [qid for qid in ids if qid not in excluded]
    values = {name: per_query_values(ranked, gold, shared) for name, ranked in rankings.items()}
    tables = {
        name: summarise(values[name], shared, ranked) for name, ranked in rankings.items()
    }
    # Paired tests: variants against the product as it stands (replacement family)
    # and against sim_base (marginal contribution inside the product's own blend).
    tests = {
        "docstring_vs_current": {m: compare(values["current"][m], values["docstring"][m]) for m in METRICS},
        "body_vs_current": {m: compare(values["current"][m], values["body"][m]) for m in METRICS},
        "docstring_vs_sim_base": {m: compare(values["sim_base"][m], values["sim_docstring"][m]) for m in METRICS},
        "body_vs_sim_base": {m: compare(values["sim_base"][m], values["sim_body"][m]) for m in METRICS},
        "body_w5_vs_sim_base": {m: compare(values["sim_base"][m], values["sim_body_w5"][m]) for m in METRICS},
    }
    # Holm within each comparison family, as the published run does.
    holm: dict[str, list[float]] = {}
    for family, per_metric in tests.items():
        order = sorted(METRICS, key=lambda m: per_metric[m]["p"])
        adjusted = stats.holm_bonferroni([per_metric[m]["p"] for m in order]).adjusted
        holm[family] = dict(zip(order, [float(f"{p:.3g}") for p in adjusted], strict=True))

    cis = {
        name: {m: [round(v, 4) for v in (lambda i: (i.low, i.high))(stats.bootstrap_ci(series, n=10_000, seed=SEED))]}
        for name, series_map in values.items()
        for m, series in series_map.items()
    }

    result = {
        "sample": {"n": N, "seed": SEED, "digest": EXPECTED_DIGEST,
                   "paired_n": len(shared), "requested": len(ids),
                   "excluded": sorted(excluded)},
        "table": tables,
        "ci95": cis,
        "tests": tests,
        "holm": holm,
        "per_query": per_query,
    }
    (OUT / "results.json").write_text(json.dumps(result, indent=1))

    print(f"\n== paired on n={len(shared)} ==")
    print(f"{'variant':<16}{'mrr@10':>8}{'ndcg@10':>9}{'r@1':>8}{'r@10':>8}{'map@10':>8}{'empty':>7}")
    for name, row in tables.items():
        print(f"{name:<16}{row['mrr@10']:>8.4f}{row['ndcg@10']:>9.4f}{row['recall@1']:>8.4f}"
              f"{row['recall@10']:>8.4f}{row['map@10']:>8.4f}{row['empty']:>7}")
    print("\n== paired tests (Cliff's d / Wilcoxon p / Holm) ==")
    for family, per_metric in tests.items():
        print(f"-- {family}")
        for metric in ("mrr@10", "ndcg@10", "recall@1", "recall@10"):
            row = per_metric[metric]
            print(f"   {metric:<10} d={row['cliffs_d']:+.4f}  p={row['p']:.3g}  "
                  f"p_holm={holm[family][metric]:.3g}  delta={row['delta_mean']:+.4f}")


if __name__ == "__main__":
    main()