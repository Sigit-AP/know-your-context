"""Institutional retrieval runner — product adapters, execution, scoring.

Layer 3 of the institutional benchmark. Layer 1 pins the datasets
(``docs/institutional/segments.md``), layer 2 is the instrument
(``metrics.py`` / ``stats.py``). This module is the only place where a
*product* is executed, and it is deliberately the thinnest layer that can be
honest:

* **One interface, three adapters.** :class:`ProductAdapter` is
  ``index(corpus) -> handle`` plus ``query(handle, text, k) -> ranked ids``.
  Everything product-specific (a CLI's exit codes, its output grammar, its
  notion of "a document") lives in the adapter. An adapter that cannot express
  the task raises :class:`Unsupported` with the structural reason; the runner
  records ``UNSUPPORTED`` and never a zero, because a zero is a score and an
  unsupported product has not been measured.
* **Identical input for every product.** A query's candidate pool is written
  once, from the dataset row, into a directory that all three adapters index.
  Pool sizes are 2–75 snippets (mean 11.29), so each query gets its own small
  corpus — that is the published RepoBench-R task shape, not a harness
  convenience.
* **Equal information.** All three adapters receive the same query prefix
  (:data:`QUERY_PREFIX_CHARS`). The cap exists because ``knowledge.query``
  accepts a ``purpose`` of at most 512 characters; applying it to every product
  keeps the comparison about retrieval instead of about who accepts a longer
  prompt.
* **Determinism.** Corpus bytes, file names, sample membership and every seed
  are fixed before the run; the corpus digest, the adapter versions and the
  sample id-list digest are written into the manifest, so a re-run can be
  compared byte for byte.
* **Fail closed.** A product whose queries fail, time out, or cannot be indexed
  is reported as ``UNSUPPORTED`` for the whole segment, never scored on the
  surviving subset.

Run it through the driver in ``bench/institutional/repobench.py``; the
pre-registration gate below is not optional.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

UNSUPPORTED = "UNSUPPORTED"

#: Every product sees at most this many characters of the query text.
QUERY_PREFIX_CHARS = 512

#: Retrieval depth requested from each product (the deepest reported cut-off).
RETRIEVAL_DEPTH = 10

REPO_ROOT = Path(__file__).resolve().parents[2]
KYC_BIN = REPO_ROOT / ".venv" / "bin" / "know-your-context"
GRAPHIFY_BIN = REPO_ROOT / ".venv" / "bin" / "graphify"
CODEGRAPH_BIN = Path(
    os.environ.get(
        "CODEGRAPH_BIN",
        "/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph",
    )
)


class Unsupported(RuntimeError):
    """Raised when a product structurally cannot express the benchmark task."""


# --------------------------------------------------------------------- corpus
@dataclass(frozen=True)
class Doc:
    """One candidate document: the dataset id, its repo path, and its bytes."""

    doc_id: str
    rel_path: str
    code: str


@dataclass(frozen=True)
class Corpus:
    """A materialised candidate pool plus the mapping products are read through."""

    root: Path
    docs: tuple[Doc, ...]
    digest: str

    @property
    def doc_ids(self) -> tuple[str, ...]:
        return tuple(doc.doc_id for doc in self.docs)


def _safe_rel_path(raw: str) -> str:
    parts = [part for part in raw.replace("\\", "/").split("/") if part not in ("", ".", "..")]
    return "/".join(parts) or "doc.py"


def materialise(docs: tuple[Doc, ...], root: Path) -> Corpus:
    """Write one ``.py`` file per candidate and return the digest of the bytes.

    File names follow the dataset's repo-relative paths so path-shaped signals
    (``pkg/mod.py`` for ``import pkg.mod``) survive for every product — that
    signal is what RepoBench-R rewards. Docs that share a path are told apart by
    a numeric suffix rather than overwriting each other; the suffix is recorded
    in the manifest, and a re-run reproduces it because the input order is the
    dataset order, not the filesystem's.
    """
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    used: set[str] = set()
    lines: list[str] = []
    # Name assignment follows doc id order, not input order, so the same pool
    # materialises to the same bytes (and the same digest) however it was read.
    for doc in sorted(docs, key=lambda item: item.doc_id):
        rel = _safe_rel_path(doc.rel_path)
        candidate = rel
        stem, suffix = os.path.splitext(rel)
        counter = 1
        while candidate in used:
            candidate = f"{stem}__{counter}{suffix}"
            counter += 1
        used.add(candidate)
        target = root / candidate
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(doc.code, encoding="utf-8")
        lines.append(f"{candidate}\t{doc.doc_id}\t{hashlib.sha256(doc.code.encode()).hexdigest()}")
    digest = hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest()
    return Corpus(root=root, docs=docs, digest=digest)


def corpus_file_map(corpus: Corpus) -> dict[str, str]:
    """Materialised relative path -> dataset doc id, matching :func:`materialise`."""
    used: set[str] = set()
    mapping: dict[str, str] = {}
    for doc in sorted(corpus.docs, key=lambda item: item.doc_id):
        rel = _safe_rel_path(doc.rel_path)
        candidate = rel
        stem, suffix = os.path.splitext(rel)
        counter = 1
        while candidate in used:
            candidate = f"{stem}__{counter}{suffix}"
            counter += 1
        used.add(candidate)
        mapping[candidate] = doc.doc_id
    return mapping


# -------------------------------------------------------------------- adapters
@dataclass
class Handle:
    """Whatever a product needs between indexing and querying."""

    corpus: Corpus
    workdir: Path
    file_map: dict[str, str]
    accepted: int
    total: int
    note: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


class ProductAdapter(Protocol):
    """The whole contract a product has to meet to enter the benchmark."""

    name: str

    def version(self) -> str: ...

    def index(self, corpus: Corpus, workdir: Path) -> Handle: ...

    def query(self, handle: Handle, query_text: str, k: int) -> list[str]: ...


#: Every child command executed through :func:`_run`, in order. The benchmark
#: drivers read this to record the exit code of each product call (a status word
#: alone cannot distinguish "refused" from "crashed"); it is append-only and
#: bounded by the caller, never read by the adapters themselves.
RUN_LOG: list[dict[str, Any]] = []


def drain_run_log() -> list[dict[str, Any]]:
    """Return and clear :data:`RUN_LOG`, so a caller can attribute exits to a cell."""
    entries = list(RUN_LOG)
    RUN_LOG.clear()
    return entries


def _run(argv: list[str], cwd: Path, timeout: int = 300) -> tuple[int, str, str, int]:
    started = time.monotonic()
    proc = subprocess.run(
        argv,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=timeout,
        env={**os.environ, "NO_COLOR": "1"},
    )
    elapsed_ms = int((time.monotonic() - started) * 1000)
    RUN_LOG.append({"argv0": Path(argv[0]).name, "verb": argv[1] if len(argv) > 1 else "", "exit": proc.returncode, "ms": elapsed_ms})
    return proc.returncode, proc.stdout, proc.stderr, elapsed_ms


class KycAdapter:
    """``know-your-context``: ingest a directory, then ``query`` its projection.

    Structural limits recorded rather than hidden: the query verb takes a
    ``purpose`` string (≤ 512 chars, honoured by the shared prefix) and answers
    with knowledge nodes, so the adapter maps node ids back to the file each
    symbol was extracted from — a mapping that reads the product's own store,
    exactly what ``get-node`` reports as ``provenance``. Node order is the
    product's relevance order; no score is exposed, so none is invented.
    """

    name = "kyc"

    #: Seconds allowed for the ``query`` call. On a whole-repository pool the
    #: first query rebuilds the projection (``repair_if_stale``), which for a
    #: 2,700-file tree takes minutes, not seconds — the default 300 s aborts a
    #: legitimate answer at the transport layer and would be recorded as a
    #: product failure instead of a slow one.
    query_timeout: int = 300

    def version(self) -> str:
        rc, out, err, _ = _run([str(KYC_BIN), "--version"], REPO_ROOT, timeout=60)
        text = (out or err).strip().splitlines()
        return text[0] if rc == 0 and text else "unknown"

    def index(self, corpus: Corpus, workdir: Path) -> Handle:
        store = workdir / "kyc.sqlite3"
        projection = workdir / "projection"
        rc, out, err, _ = _run(
            [
                str(KYC_BIN),
                "--store",
                str(store),
                "--output-root",
                str(projection),
                "ingest-directory",
                corpus.root.name,
            ],
            corpus.root.parent,
        )
        if rc != 0:
            raise Unsupported(f"ingest-directory exit {rc}: {(err or out).strip()[:300]}")
        try:
            receipt = json.loads(out)
        except json.JSONDecodeError:
            raise Unsupported(f"ingest-directory printed no JSON receipt: {out[:200]!r}") from None
        applied_rc, applied_out, applied_err, _ = _run(
            [str(KYC_BIN), "--store", str(store), "apply-ingest", "--no-rebuild"],
            corpus.root.parent,
        )
        if applied_rc != 0:
            raise Unsupported(f"apply-ingest exit {applied_rc}: {(applied_err or applied_out).strip()[:300]}")
        files = receipt.get("files", [])
        accepted = sum(1 for entry in files if entry.get("nodes", 0) > 0)
        return Handle(
            corpus=corpus,
            workdir=workdir,
            file_map=corpus_file_map(corpus),
            accepted=accepted,
            total=len(corpus.docs),
            note=f"ingest={receipt.get('status')}",
            extra={"store": str(store), "projection": str(projection)},
        )

    def query(self, handle: Handle, query_text: str, k: int) -> list[str]:
        payload = json.dumps(
            {
                "purpose": query_text[:QUERY_PREFIX_CHARS],
                # 8192 is the service's configured maximum (DEFAULT_MAX_TOKEN_BUDGET).
                "token_budget": 8192,
                "max_nodes": 128,
            }
        )
        rc, out, err, _ = _run(
            [
                str(KYC_BIN),
                "--store",
                handle.extra["store"],
                # The projection the index step built. Without this the query
                # looks in the default output root, finds nothing, and rebuilds
                # the whole projection — minutes on a 2,700-file tree, for a
                # projection that already exists.
                "--output-root",
                handle.extra.get("projection", str(handle.workdir / "projection")),
                "query",
                payload,
            ],
            handle.corpus.root.parent,
            timeout=self.query_timeout,
        )
        if rc != 0:
            raise RuntimeError(f"query exit {rc}: {(err or out).strip()[:300]}")
        try:
            response = json.loads(out)
        except json.JSONDecodeError:
            raise RuntimeError(f"query printed no JSON: {out[:200]!r}") from None
        if response.get("stale"):
            raise RuntimeError("query answered from a stale projection")
        node_ids = [item["node_id"] for item in response.get("results", [])]
        node_files = self._node_files(Path(handle.extra["store"]), node_ids)
        # File-branch nodes carry their file's *basename* as the summary, so the
        # fallback keys on basename — and refuses an ambiguous one rather than
        # guessing between two same-named files in different directories.
        by_base: dict[str, str | None] = {}
        for rel in handle.file_map:
            base = Path(rel).name
            by_base[base] = rel if base not in by_base else None
        ranked: list[str] = []
        seen: set[str] = set()
        summaries = [item.get("summary", "") for item in response.get("results", [])]
        for node_id, summary in zip(node_ids, summaries, strict=True):
            rel = node_files.get(node_id)
            if rel is None:  # file-branch nodes are summarised by their file name
                rel = by_base.get(summary.strip())
            doc_id = handle.file_map.get(rel) if rel else None
            if doc_id and doc_id not in seen:
                seen.add(doc_id)
                ranked.append(doc_id)
        return ranked[:k]

    @staticmethod
    def _node_files(store: Path, node_ids: list[str]) -> dict[str, str]:
        if not node_ids:
            return {}
        import sqlite3

        query = (
            "SELECT n.node_id, p.path FROM nodes n "
            "JOIN symbols s ON s.node_pk = n.node_pk "
            "JOIN paths p ON p.path_id = s.path_id "
            f"WHERE n.node_id IN ({','.join('?' for _ in node_ids)})"
        )
        with sqlite3.connect(f"file:{store}?mode=ro", uri=True) as conn:
            return {row[0]: row[1] for row in conn.execute(query, node_ids)}


class GraphifyAdapter:
    """``graphify``: ``update`` builds ``graph.json``, ``query`` walks it.

    ``query`` answers with a BFS neighbourhood, not a scored list, and exits 3
    when a name is ambiguous (candidates listed) and 4 when nothing matches.
    The adapter turns node order into a ranking and maps each node's ``src=``
    path to its doc id; exit 4 is an empty ranking (a true miss), anything else
    non-zero is a failure, not a zero.
    """

    name = "graphify"

    #: Seconds allowed for the ``update`` (index) call. A whole-repository tree
    #: of ~1,500 files takes minutes, and the default 300 s turns a slow success
    #: into a recorded product failure.
    index_timeout: int = 300

    def version(self) -> str:
        rc, out, err, _ = _run([str(GRAPHIFY_BIN), "--version"], REPO_ROOT, timeout=60)
        text = (out or err).strip().splitlines()
        return text[0] if rc == 0 and text else "unknown"

    def index(self, corpus: Corpus, workdir: Path) -> Handle:
        rc, out, err, _ = _run(
            [str(GRAPHIFY_BIN), "update", corpus.root.name], corpus.root.parent, timeout=self.index_timeout
        )
        if rc != 0:
            raise Unsupported(f"update exit {rc}: {(err or out).strip()[:300]}")
        graph = corpus.root / "graphify-out" / "graph.json"
        if not graph.exists():
            raise Unsupported("update produced no graph.json")
        payload = json.loads(graph.read_text(encoding="utf-8"))
        nodes = payload.get("nodes", [])
        sources = {node.get("source_file") or node.get("src") or "" for node in nodes}
        accepted = len({Path(s).name for s in sources if s})
        note = "pre-#1504 node-id scheme" if "pre-#1504" in (err or "") else ""
        return Handle(
            corpus=corpus,
            workdir=workdir,
            file_map=corpus_file_map(corpus),
            accepted=min(accepted, len(corpus.docs)),
            total=len(corpus.docs),
            note=note,
            extra={"graph": str(graph)},
        )

    def query(self, handle: Handle, query_text: str, k: int) -> list[str]:
        rc, out, err, _ = _run(
            [
                str(GRAPHIFY_BIN),
                "query",
                query_text[:QUERY_PREFIX_CHARS],
                "--graph",
                handle.extra["graph"],
                "--budget",
                "4000",
            ],
            handle.corpus.root.parent,
        )
        if rc == 4:  # documented: no node matches
            return []
        if rc not in (0, 3):
            raise RuntimeError(f"query exit {rc}: {(err or out).strip()[:300]}")
        root_name = handle.corpus.root.name
        ranked: list[str] = []
        seen: set[str] = set()
        for match in re.finditer(r"^NODE .*?\[src=([^\]\s]+)", out, flags=re.MULTILINE):
            src = match.group(1)
            rel = src[len(root_name) + 1 :] if src.startswith(root_name + "/") else src
            doc_id = handle.file_map.get(rel)
            if doc_id and doc_id not in seen:
                seen.add(doc_id)
                ranked.append(doc_id)
            if len(ranked) >= k:
                break
        return ranked[:k]


class CodegraphAdapter:
    """``codegraph``: ``init`` builds an index, ``query --json`` scores symbols.

    Each hit carries ``node.filePath`` and a score; the adapter keeps the best
    score per file and ranks files by it, passing the raw pairs through
    :func:`bench.institutional.metrics.rank_by_score` so ties break the one
    documented way.
    """

    name = "codegraph"

    #: Seconds allowed for ``init`` on a whole-repository tree; see
    #: :attr:`GraphifyAdapter.index_timeout`.
    index_timeout: int = 300

    def version(self) -> str:
        rc, out, err, _ = _run([str(CODEGRAPH_BIN), "-V"], REPO_ROOT, timeout=60)
        text = (out or err).strip().splitlines()
        return f"codegraph {text[0].strip()}" if rc == 0 and text else "unknown"

    def index(self, corpus: Corpus, workdir: Path) -> Handle:
        rc, out, err, _ = _run(
            [str(CODEGRAPH_BIN), "init", str(corpus.root)], workdir, timeout=self.index_timeout
        )
        if rc != 0:
            raise Unsupported(f"init exit {rc}: {(err or out).strip()[:300]}")
        match = re.search(r"Indexed (\d+) files", out)
        accepted = int(match.group(1)) if match else 0
        return Handle(
            corpus=corpus,
            workdir=workdir,
            file_map=corpus_file_map(corpus),
            accepted=min(accepted, len(corpus.docs)),
            total=len(corpus.docs),
        )

    def query(self, handle: Handle, query_text: str, k: int) -> list[str]:
        rc, out, err, _ = _run(
            [
                str(CODEGRAPH_BIN),
                "query",
                query_text[:QUERY_PREFIX_CHARS],
                "-p",
                str(handle.corpus.root),
                "-l",
                str(max(k * 4, 20)),
                "--json",
            ],
            handle.workdir,
        )
        if rc != 0:
            raise RuntimeError(f"query exit {rc}: {(err or out).strip()[:300]}")
        try:
            hits = json.loads(out) if out.strip() else []
        except json.JSONDecodeError:
            raise RuntimeError(f"query printed no JSON: {out[:200]!r}") from None
        best: dict[str, float] = {}
        for hit in hits:
            node = hit.get("node", {})
            doc_id = handle.file_map.get(node.get("filePath", ""))
            if doc_id is None:
                continue
            best[doc_id] = max(best.get(doc_id, float("-inf")), float(hit.get("score", 0.0)))
        if not best:
            return []
        from bench.institutional.metrics import rank_by_score

        ranked = rank_by_score(list(best), list(best.values()))
        return [doc for doc in ranked if isinstance(doc, str)][:k]


ADAPTERS: dict[str, type[ProductAdapter]] = {
    "kyc": KycAdapter,
    "graphify": GraphifyAdapter,
    "codegraph": CodegraphAdapter,
}


# ------------------------------------------------------------------- execution
@dataclass
class QueryRun:
    """One product's answer for one query, with everything needed to audit it."""

    qid: str
    product: str
    status: str  # "OK" | "UNSUPPORTED" | "ERROR"
    ranked: list[str]
    accepted_files: int
    total_files: int
    elapsed_ms: int
    detail: str = ""

    def to_json(self) -> dict[str, Any]:
        return {
            "qid": self.qid,
            "product": self.product,
            "status": self.status,
            "ranked": self.ranked,
            "accepted_files": self.accepted_files,
            "total_files": self.total_files,
            "elapsed_ms": self.elapsed_ms,
            "detail": self.detail,
        }


def run_query(
    adapter: ProductAdapter,
    qid: str,
    docs: tuple[Doc, ...],
    query_text: str,
    workdir: Path,
    k: int = RETRIEVAL_DEPTH,
) -> QueryRun:
    """Index this query's pool with ``adapter`` and ask it to rank the pool."""
    started = time.monotonic()
    root = workdir / "corpus"
    corpus = materialise(docs, root)
    try:
        handle = adapter.index(corpus, workdir)
    except Unsupported as exc:
        return QueryRun(qid, adapter.name, UNSUPPORTED, [], 0, len(docs), 0, str(exc))
    except Exception as exc:  # noqa: BLE001 — a crash is data, recorded with its message
        return QueryRun(qid, adapter.name, "ERROR", [], 0, len(docs), 0, f"index: {exc!r}")
    try:
        ranked = adapter.query(handle, query_text, k)
    except Exception as exc:  # noqa: BLE001
        return QueryRun(qid, adapter.name, "ERROR", [], handle.accepted, handle.total, 0, f"query: {exc!r}")
    return QueryRun(
        qid=qid,
        product=adapter.name,
        status="OK",
        ranked=list(ranked),
        accepted_files=handle.accepted,
        total_files=handle.total,
        elapsed_ms=int((time.monotonic() - started) * 1000),
        detail=handle.note,
    )


# --------------------------------------------------------------- pre-registration
_DECLARATION = re.compile(
    r"^(sample_size|per_repo|seed|alpha|cutoffs|metrics|correction|sample_digest)\s*:\s*(.+)$", re.MULTILINE
)


def read_preregistration(path: Path) -> dict[str, str]:
    """Parse the declared design out of the pre-registration markdown.

    The runner refuses to start unless the declaration exists: a benchmark whose
    sample was chosen after the numbers were seen is a story, not a measurement.
    """
    if not path.exists():
        raise SystemExit(f"refusing to run: no pre-registration at {path}")
    return {key: value.strip() for key, value in _DECLARATION.findall(path.read_text(encoding="utf-8"))}


def enforce_preregistration(path: Path, sample_size: int, seed: int) -> dict[str, str]:
    declared = read_preregistration(path)
    if "sample_size" not in declared or "seed" not in declared:
        raise SystemExit(f"refusing to run: {path} declares no sample_size/seed")
    declared_n = int(declared["sample_size"])
    declared_seed = int(declared["seed"])
    if declared_n != sample_size:
        raise SystemExit(
            f"refusing to run: pre-registration declares sample_size={declared_n}, "
            f"this run asks for {sample_size} (an amendment is required, not a resize)"
        )
    if declared_seed != seed:
        raise SystemExit(
            f"refusing to run: pre-registration declares seed={declared_seed}, " f"this run asks for {seed}"
        )
    return declared


# --------------------------------------------------------------------- scoring
def score_runs(
    runs: list[QueryRun],
    gold: dict[str, tuple[str, ...]],
    products: list[str],
    *,
    bootstrap_seed: int,
    alpha: float,
    resamples: int = 10_000,
) -> dict[str, Any]:
    """Per-product metrics with CI, plus paired tests against the reference."""
    from bench.institutional import stats
    from bench.institutional.metrics import map_at_k, mrr_at_k, ndcg_at_k, recall_at_k

    metric_fns = {
        "mrr@10": lambda ranked, gold_ids: mrr_at_k(ranked, gold_ids, 10),
        "ndcg@10": lambda ranked, gold_ids: ndcg_at_k(ranked, gold_ids, 10),
        "recall@1": lambda ranked, gold_ids: recall_at_k(ranked, gold_ids, 1),
        "recall@5": lambda ranked, gold_ids: recall_at_k(ranked, gold_ids, 5),
        "recall@10": lambda ranked, gold_ids: recall_at_k(ranked, gold_ids, 10),
        "map@10": lambda ranked, gold_ids: map_at_k(ranked, gold_ids, 10),
    }
    by_product: dict[str, dict[str, QueryRun]] = {name: {} for name in products}
    for run in runs:
        # A product excluded from `products` (UNSUPPORTED for the segment) keeps
        # its raw records but contributes no cell — never a zero, never a partial
        # subset silently standing in for the whole.
        if run.status == "OK" and run.product in by_product:
            by_product[run.product][run.qid] = run

    # Pairing: a query enters the comparison only when every product answered
    # it, so no product is compared on a larger or easier subset (LEDGER L-015).
    successful = {name: set(by_product[name]) for name in products}
    shared = set.intersection(*successful.values()) if successful else set()
    coverage = {
        name: {
            "answered": len(by_product[name]),
            "requested": sum(1 for r in runs if r.product == name),
            "accepted_files": sum(r.accepted_files for r in by_product[name].values()),
            "offered_files": sum(r.total_files for r in by_product[name].values()),
            "empty_rankings": sum(1 for r in by_product[name].values() if not r.ranked),
        }
        for name in products
    }

    per_query: dict[str, dict[str, dict[str, float]]] = {name: {} for name in products}
    for name in products:
        for qid in sorted(shared):
            ranked = by_product[name][qid].ranked
            gold_ids = gold[qid]
            per_query[name][qid] = {metric: fn(ranked, gold_ids) for metric, fn in metric_fns.items()}

    table: dict[str, Any] = {"products": products, "coverage": coverage, "paired_n": len(shared), "metrics": {}}
    for metric in metric_fns:
        table["metrics"][metric] = {}
        for name in products:
            values = [per_query[name][qid][metric] for qid in sorted(shared)]
            if len(values) < 2:
                table["metrics"][metric][name] = {"point": None, "ci": None}
                continue
            interval = stats.bootstrap_ci(values, n=resamples, alpha=alpha, seed=bootstrap_seed)
            table["metrics"][metric][name] = {
                "point": interval.point,
                "ci_low": interval.low,
                "ci_high": interval.high,
                "n": len(values),
            }

    # One Holm family per opponent, across that opponent's metrics, as the
    # instrument's README requires: opponents are never pooled.
    reference = products[0]
    comparisons: list[dict[str, Any]] = []
    family: dict[str, list[dict[str, Any]]] = {}
    for opponent in products[1:]:
        family[opponent] = []
        for metric in metric_fns:
            a = [per_query[reference][qid][metric] for qid in sorted(shared)]
            b = [per_query[opponent][qid][metric] for qid in sorted(shared)]
            if len(a) < 2:
                continue
            test = stats.paired_wilcoxon(a, b)
            entry = {
                "opponent": opponent,
                "metric": metric,
                "reference_mean": sum(a) / len(a) if a else None,
                "opponent_mean": sum(b) / len(b) if b else None,
                "delta": stats.effect_size_cliffs_delta(a, b) if a else None,
                "p_value": test.p_value,
                "wilcoxon_method": test.method,
                "n_pairs": test.n,
            }
            family[opponent].append(entry)
            comparisons.append(entry)
    for entries in family.values():
        if not entries:
            continue
        holm = stats.holm_bonferroni([entry["p_value"] for entry in entries], alpha=alpha)
        for entry, adjusted, rejected in zip(entries, holm.adjusted, holm.rejected, strict=True):
            entry["p_holm"] = adjusted
            entry["rejected"] = rejected
    table["comparisons"] = comparisons
    table["power"] = {opponent: stats.power_note(len(shared), alpha=alpha) for opponent in products[1:]}
    table["per_query"] = per_query
    return table


def verdict(table: dict[str, Any], metric: str = "mrr@10", min_delta: float = 0.147) -> dict[str, Any]:
    """Apply the pre-registered decision rule to the measured table.

    A win needs all three: an ``ADEQUATE`` power verdict, a Holm-adjusted
    ``p <= alpha``, and a Cliff's delta above the "negligible" threshold in the
    direction claimed. Anything less is reported as a difference we cannot
    defend, which is not the same as no difference.
    """
    reference = table["products"][0]
    out: dict[str, Any] = {"reference": reference, "metric": metric, "claims": {}}
    for entry in table["comparisons"]:
        if entry["metric"] != metric:
            continue
        note = table["power"][entry["opponent"]]
        adequate = note.startswith("ADEQUATE")
        significant = bool(entry.get("rejected"))
        dominates = abs(entry["delta"]) >= min_delta and (entry["delta"] > 0) == (
            entry["reference_mean"] > entry["opponent_mean"]
        )
        claim = "WIN" if (adequate and significant and dominates) else "NO CLAIM"
        out["claims"][entry["opponent"]] = {
            "claim": claim,
            "adequate_power": adequate,
            "holm_significant": significant,
            "delta": entry["delta"],
            "power_note": note,
        }
    return out


# -------------------------------------------------------------------- manifest
def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sample_ids(rows: list[dict[str, Any]], n: int, seed: int) -> list[str]:
    """Fixed-seed sample of query ids, drawn once and recorded by digest."""
    import random

    ids = sorted(str(row["qid"]) for row in rows)
    if n > len(ids):
        raise SystemExit(f"sample size {n} exceeds the {len(ids)} available queries")
    return sorted(random.Random(seed).sample(ids, n))


def id_list_digest(ids: list[str]) -> str:
    return hashlib.sha256(("\n".join(sorted(ids)) + "\n").encode()).hexdigest()