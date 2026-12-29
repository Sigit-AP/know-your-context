"""L1 serial baseline runner: kyc vs graphify vs codegraph.

Executes the frozen wave plan (docs/research/next-benchmark-wave.md) against
the admitted L1 corpus. One JSON row per (product, repetition) per the §3 raw
contract, appended to per-product append-only ledgers. Serial only, 3 clean
repetitions, fresh stores per rep, raw stdout/stderr captured per cell.

Subcommands:
  identity   pin product executables + versions + sha256 (G9 evidence)
  fanout     stage per-product corpus copies + independent rehash (G6)
  run        serial 3x(3 products) measured window
  report     median+band per metric and PARSIAL verdict table from ledgers

Scope note: this module is both harness and per-metric verdict computer; the
verdict math is pure functions over ledger rows and unit-tested.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import resource
import shutil
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NoReturn

# This module is run both as ``python -m bench.competitive.runners.l1_baseline`` (the
# documented form) and as a bare script; only ``-m`` puts the repo root on sys.path,
# so the bootstrap below is what lets the same file import the verifier either way.
REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from bench.competitive.coverage import (  # noqa: E402
    COVERAGE_SCHEMA,
    count_corpus_files,
    coverage_line,
    coverage_rows,
    parse_coverage,
    validate_coverage,
)
from bench.competitive.verifier import (  # noqa: E402
    FREEZE_SUBDIR,
    INSTRUMENT_ROOT,
    POINTER_FILENAME,
    CrossWindowComparison,
    write_run_freeze,
)
from bench.competitive.verifier import pairwise_verdict as verifier_pairwise_verdict  # noqa: E402

# v3: rows carry ``window_id`` and the manifest carries ``code_identity``, ``freeze``
# and ``window_id``. Rows are keyed by this version, so v2 rows must not be mixed in.
RUNNER_VERSION = "l1-baseline.v3"
LEVEL = "L1"
REPETITIONS = (1, 2, 3)
PRODUCTS = ("kyc", "graphify", "codegraph")
INGEST_TIMEOUT_S = 600
QUERY_TIMEOUT_S = 120
RSS_POLL_S = 0.05
BELUM_TERUKUR = "BELUM TERUKUR"
# Pairwise cell whose two sides sit in different (or unidentified) host windows: the
# tolerance is a within-window band, so no comparison is published for it.
CROSS_WINDOW = "TIDAK DIBANDINGKAN"

DEFAULT_BENCH_ROOT = REPO / ".cache" / "competitive-acquisition" / "benchmarks" / "L1"
DEFAULT_CANONICAL = REPO / ".cache" / "competitive-acquisition" / "admitted" / "L1"
DEFAULT_MANIFEST = DEFAULT_BENCH_ROOT / "query-manifest-L1.json"

DEFAULT_PRODUCTS = {
    "kyc": {
        "executable": str(REPO / ".venv" / "bin" / "know-your-context"),
        "version_argv": ["--version"],
        "artifact": "kyc sqlite bytes (--store file)",
    },
    "graphify": {
        "executable": str(REPO / ".venv" / "bin" / "graphify"),
        "version_argv": ["--version"],
        "artifact": "graphify-out/graph.json bytes",
        "env_path_strip": ["/usr/local/bin"],  # exclude graphify 0.9.91
    },
    "codegraph": {
        "executable": "/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph",
        "version_argv": ["--version"],
        "artifact": ".codegraph/ directory bytes (sqlite + wasm)",
    },
}

# Metric registry: direction + absolute tolerance floor (score schema §3).
# `normalize` marks the CPU-bound metrics whose absolute gate is divided by the
# in-window calibration factor (docs/research/l1-throughput-calibration.md §4.2);
# deterministic metrics never are.  `threshold` is the absolute protected gate
# at f = 1.00 — P5/P6/P7 of docs/research/l1-run4-gate.md §3.2, previously
# prose only, which is why no run could be gated on them.
METRICS = {
    "ingest_wall_s": {"direction": "lower", "floor": 1.0, "normalize": True,
                      "gate": "P5", "threshold": 3.29},
    "ingest_peak_rss_mb": {"direction": "lower", "floor": 10.0, "normalize": False},
    "ingest_artifact_mb": {"direction": "lower", "floor": 0.0, "normalize": False,
                           "rel": 0.02, "abs_cap": 0.02},
    "query_all_p50_ms": {"direction": "lower", "floor": 100.0, "normalize": True,
                         "gate": "P6", "threshold": 685.0},
    "solo_w1_p50_ms": {"direction": "lower", "floor": 100.0, "normalize": True,
                       "gate": "P7", "threshold": 723.0},
    "query_peak_agg_rss_mb": {"direction": "lower", "floor": 10.0, "normalize": False},
    "w1_hit_rate": {"direction": "higher", "floor": 0.0, "normalize": False},
    "w2_hit_rate": {"direction": "higher", "floor": 0.0, "normalize": False},
    "query_error_rate": {"direction": "lower", "floor": 0.01, "normalize": False},
    "query_sigkill": {"direction": "lower", "floor": 1.0, "normalize": False},
}

PROTECTED_METRICS = tuple(m for m, spec in METRICS.items() if spec.get("threshold") is not None)

# In-window throughput calibration (docs/research/l1-throughput-calibration.md
# §4).  The calibrator is the pinned third-party codegraph ingest cell: a product
# must never be its own yardstick.  REF is codegraph's run8 median ingest cpu_s.
CALIB_PRODUCT = "codegraph"
CALIB_REF_CPU_S = 5.578
CALIB_MIN_SAMPLES = 9            # §4.2(1): 3 pre-window, 3 mid-window, 3 post
CALIB_MIN_PREWINDOW_SAMPLES = 3  # the probe is a refusal check, not the calibration
CALIB_MAX_F = 2.50               # §4.2(3): f above this => HOST_NOT_CERTIFIABLE
CALIB_MAX_SPREAD = 1.15          # §4.2(4): max/min above this => WINDOW_UNSTABLE
#
# Stationarity response (run10 finding 06), decided from measurement, not taste.
# Recomputed from run10/run-manifest.json in EXECUTION order (the report quotes
# the sorted list): pre-01 7.493, pre-02 6.703, pre-03 6.753, mid-01 7.120,
# mid-02 6.667, mid-03 6.718, post-01 7.457, post-02 6.831, post-03 6.463.
#   max/min               1.1594  (fails the 1.15 rule by 0.8 %)
#   block medians         6.7533 -> 6.8313, block_ratio 1.0116  (flat)
#   least-squares slope   -0.0455 CPU-s/sample                   (not a ramp)
#   first-of-block ratio  1.1137 / 1.0639 / 1.1219, median 1.1137
# So the window is not drifting upward; the FIRST cell of each block pays ~11 %
# more than the rest of its own block.  That is a cold-start artifact that lands
# once per block, and max/min sees it three times.
# Response: keep the 1.15 rule, keep the 4-minute window, keep 9 samples, and
# publish the shape so "unstable" is a measurement rather than an adjective.
#   * a longer window is not a fix — on a real ramp max/min is non-decreasing in
#     the number of draws, and project_drifted_spread() shows +0.124/sample trend
#     taking run10 from 1.159 to 1.217 (6 min) and 1.332 (8 min);
#   * more samples are not a fix for the same reason, and would add more
#     cold-start cells rather than fewer;
#   * drift-aware normalisation would let a host whose trend exceeds a
#     threshold's headroom certify that threshold — run10's P5 headroom is 14 %
#     and its observed spread is 16 %, so the correction would be larger than
#     the margin it is protecting, and nothing on disk bounds that correction;
#   * dropping the first cell of each block would change what the calibrator
#     measures after seeing the result, which is indistinguishable from choosing
#     a statistic that passes.  The artifact is recorded, not exploited.
CALIB_BLOCK_COUNT = 3            # pre / mid / post blocks the shape analysis compares


# ------------------------------------------------------------ probe contract
# run10 findings 01-03 (docs/research/l1-run10-report.md): the pre-window probe
# must be the same codegraph cell the window calibrates with, and a probe whose
# *format* is wrong must never be reported as a host fault.
PROBE_LOCATION_SUBDIR = ".prewindow-probe"   # staged under bench_root => same git root as run_dir
PREWINDOW_PROBE_FILENAME = "prewindow-probe.jsonl"
PROBE_FIELD_CANONICAL = "cg_cpu"             # the only CPU field this harness emits
PROBE_LEGACY_CPU_FIELDS = ("cpu_s",)         # accepted on read (run10 attempt 1 wrote this)
PROBE_ACCEPTED_CPU_FIELDS = (PROBE_FIELD_CANONICAL, *PROBE_LEGACY_CPU_FIELDS)
PROBE_ROW_FIELDS = frozenset({
    "tag", "ts", "note", "cell", "in_band", "argv", "sample_dir",
    "exit", "timed_out", "wall_s", "cg_wall", "kyc_cpu", "kyc_wall",
    *PROBE_ACCEPTED_CPU_FIELDS,
})
PROBE_SUMMARY_FIELDS = frozenset({
    "probe", "count", "ts", "calibration", "cpu_samples", "in_band",
    "band_rule", "ref_cpu_s", "host", "cell",
})
# A refusal is a class, not a sentence: the exit code is the machine contract.
REFUSAL_EXIT_CODES = {"NONE": 0, "HOST": 1, "FORMAT": 4, "PROBE_CELL": 5}
REFUSAL_LABELS = {
    "HOST": "pre-window probe not admissible",
    "FORMAT": "pre-window probe format",
    "PROBE_CELL": "pre-window probe cell mismatch",
}


# --------------------------------------------------------------------- helpers


def utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def nearest_rank_p50(values: list[float]) -> float | None:
    """Nearest-rank p50: sorted ceil(0.5*n)-th (1-indexed). Convention recorded."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, -(-len(ordered) // 2))  # ceil(n/2)
    return ordered[rank - 1]


def median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    return ordered[mid] if n % 2 else (ordered[mid - 1] + ordered[mid]) / 2


def median_band(values: list[float | None]) -> dict:
    clean = [v for v in values if v is not None]
    if not clean:
        return {"median": None, "min": None, "max": None, "n": 0}
    return {"median": median(clean), "min": min(clean), "max": max(clean), "n": len(clean)}


class RefusedWindow(SystemExit):
    """A pre-window refusal: a message for humans and a pinned code for the gate.

    ``SystemExit`` normally carries either a message (exit 1) or a code.  The
    refusal contract needs both, so the message is printed by ``_refuse`` and the
    exception carries the code while still stringifying to the message that
    ``pytest.raises(match=...)`` and the CLI log both read.
    """

    def __init__(self, message: str, refusal_class: str, code: int) -> None:
        super().__init__(code)
        self.message = message
        self.refusal_class = refusal_class
        self.code = code

    def __str__(self) -> str:
        return self.message


def _refuse(message: str, refusal_class: str) -> NoReturn:
    """Print a refusal and exit with that class's pinned code (0 is not a refusal)."""
    if refusal_class not in REFUSAL_EXIT_CODES or REFUSAL_EXIT_CODES[refusal_class] == 0:
        raise ValueError(f"not a refusal class: {refusal_class!r}")
    code = REFUSAL_EXIT_CODES[refusal_class]
    sys.stderr.write(message + "\n")
    raise RefusedWindow(message, refusal_class, code)


def _proc_status_kb(pid: int, key: str = "VmHWM") -> int:
    try:
        with open(f"/proc/{pid}/status") as fh:
            for line in fh:
                if line.startswith(key + ":"):
                    return int(line.split()[1])
    except (FileNotFoundError, ProcessLookupError, ValueError, IndexError):
        return 0
    return 0


def _descendants(root_pid: int) -> list[int]:
    """All descendants of root_pid via one /proc ppid sweep."""
    children: dict[int, list[int]] = {}
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        pid = int(entry)
        try:
            with open(f"/proc/{pid}/stat") as fh:
                parts = fh.read().rsplit(")", 1)[1].split()
            ppid = int(parts[1])
        except (FileNotFoundError, ProcessLookupError, IndexError, ValueError):
            continue
        children.setdefault(ppid, []).append(pid)
    out: list[int] = []
    stack = [root_pid]
    while stack:
        pid = stack.pop()
        out.append(pid)
        stack.extend(children.get(pid, []))
    return out


def tree_hwm_kb(root_pid: int) -> int:
    """Sum of VmHWM (peak RSS) across the process tree rooted at root_pid."""
    return sum(_proc_status_kb(pid) for pid in _descendants(root_pid))


@dataclass
class TimedResult:
    wall_s: float
    cpu_s: float          # child user+sys delta via getrusage(RUSAGE_CHILDREN)
    peak_rss_mb: float    # max polled tree VmHWM sum
    exit_code: int | None
    timed_out: bool
    sigkill: bool
    stdout_path: str
    stderr_path: str
    stdout_sha256: str
    stderr_sha256: str


def run_timed(
    argv: list[str],
    *,
    cwd: Path,
    env: dict | None,
    timeout_s: int,
    stdout_path: Path,
    stderr_path: Path,
) -> TimedResult:
    """Run one cell command; capture raw streams, wall/child-CPU/peak-RSS.

    RSS sampling method (recorded in run manifest): poll VmHWM of every
    descendant of the spawned process-group leader via /proc every 50 ms plus
    a final sample after wait; peak = max over polls of the per-tree sum.
    """
    stdout_path.parent.mkdir(parents=True, exist_ok=True)
    peak_kb = 0
    stop = threading.Event()

    def poll(proc_pid: int) -> None:
        nonlocal peak_kb
        while not stop.is_set():
            peak_kb = max(peak_kb, tree_hwm_kb(proc_pid))
            stop.wait(RSS_POLL_S)

    ru_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    with open(stdout_path, "wb") as out, open(stderr_path, "wb") as err:
        proc = subprocess.Popen(
            argv, cwd=str(cwd), env=env, stdout=out, stderr=err,
            start_new_session=True,
        )
        poller = threading.Thread(target=poll, args=(proc.pid,), daemon=True)
        poller.start()
        timed_out = False
        try:
            proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        peak_kb = max(peak_kb, tree_hwm_kb(proc.pid))
        stop.set()
        poller.join(timeout=2)
    wall = time.monotonic() - start
    ru_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = (ru_after.ru_utime + ru_after.ru_stime) - (ru_before.ru_utime + ru_before.ru_stime)
    sigkill = proc.returncode is not None and proc.returncode < 0 and (
        -proc.returncode == signal.SIGKILL
    )
    return TimedResult(
        wall_s=wall,
        cpu_s=cpu,
        peak_rss_mb=peak_kb / 1024.0,
        exit_code=proc.returncode,
        timed_out=timed_out,
        sigkill=sigkill,
        stdout_path=str(stdout_path),
        stderr_path=str(stderr_path),
        stdout_sha256=sha256_file(stdout_path),
        stderr_sha256=sha256_file(stderr_path),
    )


def dir_bytes(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            total += (Path(root) / name).stat().st_size
    return total


# ------------------------------------------------------------------ products


def probe_argv(product: str, exe: str, rep_dir: Path) -> dict:
    """B2: return the exact argv the benchmark will use for probe validation.

    This ensures the resolvability probe de-risks the planned benchmark verbs,
    not different ones.
    """
    ingest, _ = ingest_argv(product, exe, rep_dir)
    queries = [
        {"workload": "W1", "target": "<probe>", "id": "probe-w1"},
        {"workload": "W2", "query": "<probe>", "budget_tokens": 1024, "id": "probe-w2"},
    ]
    query_w1, _ = query_argv(product, exe, rep_dir, queries[0])
    query_w2, _ = query_argv(product, exe, rep_dir, queries[1])
    return {"ingest": ingest, "query_w1": query_w1, "query_w2": query_w2}


def product_env(product: str, spec: dict) -> dict:
    env = dict(os.environ)
    strip = spec.get("env_path_strip") or []
    if strip:
        parts = [p for p in env.get("PATH", "").split(os.pathsep) if p not in strip]
        env["PATH"] = os.pathsep.join(parts)
    env["NO_COLOR"] = "1"
    return env


def ingest_argv(product: str, exe: str, rep_dir: Path) -> tuple[list[str], Path]:
    """Return (argv, cwd). The ingest cell per plan §3."""
    if product == "kyc":
        # cwd=rep_dir, input path relative: KYC pins the ingestion root at cwd.
        store = rep_dir / "kyc.sqlite3"
        argv = [exe, "--store", str(store), "ingest-directory", "input", "--max-files", "1024"]
        return argv, rep_dir
    if product == "graphify":
        return [exe, "update", "input", "--force"], rep_dir
    if product == "codegraph":
        return [exe, "init", "-y", "input"], rep_dir
    raise ValueError(product)


def query_argv(product: str, exe: str, rep_dir: Path, query: dict) -> tuple[list[str], Path]:
    if product == "kyc":
        store = rep_dir / "kyc.sqlite3"
        if query["workload"] == "W1":
            argv = [exe, "--store", str(store), "codeintel", "callers-of",
                    query["target"], "--depth", "1"]
        else:
            payload = json.dumps({"purpose": query["query"], "token_budget": query["budget_tokens"]})
            argv = [exe, "--store", str(store), "query", payload]
        return argv, rep_dir
    if product == "graphify":
        graph = rep_dir / "graphify-out" / "graph.json"
        if query["workload"] == "W1":
            argv = [exe, "explain", query["target"], "--graph", str(graph)]
        else:
            argv = [exe, "query", query["query"], "--budget", str(query["budget_tokens"]),
                    "--graph", str(graph)]
        return argv, rep_dir
    if product == "codegraph":
        inp = rep_dir / "input"
        if query["workload"] == "W1":
            argv = [exe, "callers", query["target"], "-p", str(inp), "--json"]
        else:
            # B4: CodeGraph has no token-budget flag; --limit 10 is a result-count
            # cap. The limitation is declared in the run manifest and query row.
            argv = [exe, "query", query["query"], "-p", str(inp), "--json", "--limit", "10"]
        return argv, rep_dir
    raise ValueError(product)


def classify_hit(product: str, query: dict, stdout: bytes, exit_code: int | None,
                 timed_out: bool) -> dict:
    """Deterministic hit/error classification per product exit semantics.

    Returns {hit, result_count, error, ambiguous}. A non-zero exit outside the
    documented no-match code is an error; a timeout is an error.
    """
    answer_ids = query["expected"]["answer_ids"]
    text = stdout.decode("utf-8", errors="replace")
    if timed_out:
        return {"hit": False, "result_count": 0, "error": "timeout", "ambiguous": False}
    data = None
    try:
        data = json.loads(text)
    except (ValueError, json.JSONDecodeError):
        data = None
    if product == "kyc":
        if data is not None and "error" in data:
            return {"hit": False, "result_count": 0,
                    "error": str(data["error"].get("code", "error")), "ambiguous": False}
        if query["workload"] == "W1":
            ok = bool(data and data.get("root"))
            return {"hit": ok, "result_count": int(data.get("total", 0)) if data else 0,
                    "error": None if ok else "no_root", "ambiguous": False}
        nodes = data.get("node_versions", {}) if data else {}
        hit = any(aid in text for aid in answer_ids)
        return {"hit": hit, "result_count": len(nodes),
                "error": None if data is not None else "unparseable", "ambiguous": False}
    if product == "graphify":
        if exit_code == 3:
            return {"hit": True, "result_count": 0, "error": None, "ambiguous": True}
        if exit_code == 4:
            return {"hit": False, "result_count": 0, "error": None, "ambiguous": False}
        if exit_code != 0:
            return {"hit": False, "result_count": 0,
                    "error": f"exit_{exit_code}", "ambiguous": False}
        if query["workload"] == "W1":
            hit = query["target"] in text
            count = text.count("NODE ") + (1 if hit else 0)
            return {"hit": hit, "result_count": count, "error": None, "ambiguous": False}
        hit = any(aid in text for aid in answer_ids)
        return {"hit": hit, "result_count": text.count("NODE "), "error": None, "ambiguous": False}
    if product == "codegraph":
        if exit_code != 0:
            return {"hit": False, "result_count": 0,
                    "error": f"exit_{exit_code}", "ambiguous": False}
        if query["workload"] == "W1":
            targets = (data or {}).get("targets", [])
            ncall = sum(len(d.get("callers", [])) for d in (data or {}).get("definitions", []))
            return {"hit": bool(targets), "result_count": ncall,
                    "error": None if targets else "no_targets", "ambiguous": False}
        results = data if isinstance(data, list) else []
        paths = [str(r.get("node", {}).get("filePath", "")) for r in results]
        hit = any(any(aid in p for aid in answer_ids) for p in paths)
        return {"hit": hit, "result_count": len(results), "error": None, "ambiguous": False}
    raise ValueError(product)


# --------------------------------------------------------------------- ledger


def ledger_key(row: dict) -> tuple:
    return (row["run_id"], row["level"], row["product"], row["repetition"])


def append_ledger(path: Path, row: dict) -> None:
    """Append-only ledger write; duplicate (run, level, product, rep) rejected."""
    existing = set()
    if path.exists():
        with open(path) as fh:
            for line in fh:
                line = line.strip()
                if line:
                    existing.add(ledger_key(json.loads(line)))
    key = ledger_key(row)
    if key in existing:
        raise ValueError(f"duplicate ledger key rejected: {key}")
    with open(path, "a") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")


def load_ledger(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    keys = [ledger_key(r) for r in rows]
    if len(set(keys)) != len(keys):
        raise ValueError(f"duplicate keys in {path}")
    return rows


# ------------------------------------------------------------------ pipeline


def stage_fresh_input(product: str, canonical: Path, rep_dir: Path) -> None:
    """Fresh byte-identical corpus copy per (product, rep).

    B5: excludes the root manifest.json (corpus metadata, not content) so the
    staged input contains exactly the 100 measured files, matching the fan-out
    contract.
    """
    dest = rep_dir / "input"
    if dest.exists():
        shutil.rmtree(dest)
    rep_dir.mkdir(parents=True, exist_ok=True)

    def _ignore(_dir: str, names: list[str]) -> set[str]:
        return {"manifest.json"} & set(names)

    shutil.copytree(canonical, dest, symlinks=True, ignore=_ignore)


def _read_text(path: Path) -> str:
    """Product stdout, tolerant of a non-UTF-8 byte in it: never lose a whole run to a decode."""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def coverage_block(bench_root: Path, *, products: tuple[str, ...] = PRODUCTS) -> dict:
    """Aggregate each product's accepted-file declaration from its measured reps (L-015).

    The ledger rows already carry the per-cell coverage; the manifest restates it once
    per product so a reader of ``run-manifest.json`` cannot take a cross-product metric
    without the input split.  A product whose reps disagree keeps every value and is
    marked ``consistent: False`` — the disagreement is evidence, not noise to collapse.
    """
    block: dict[str, Any] = {"schema": COVERAGE_SCHEMA, "products": {},
                             "note": ("cross-product metrics below compare these accepted "
                                      "subsets, not one shared corpus: read every metric "
                                      "with its product's coverage (L-015)")}
    corpus_counts: set[int] = set()
    for product in products:
        rows = load_ledger(Path(bench_root) / f"ledger-{product}.jsonl")
        entries = [row["ingest"]["coverage"] for row in rows
                   if isinstance(row.get("ingest"), dict)
                   and isinstance(row["ingest"].get("coverage"), dict)]
        if not entries:
            # No ledger row in this run carries a coverage declaration (run7-run10).
            # Omitting the product is honest: a fabricated "0/0 accepted everything"
            # entry would look like a declaration.
            continue
        first = entries[0]
        accepted = [entry.get("accepted_files") for entry in entries]
        corpus_counts.update(entry.get("corpus_files") for entry in entries
                             if isinstance(entry.get("corpus_files"), int))
        block["products"][product] = {
            **first,
            "per_rep_accepted": accepted,
            "consistent": len(set(accepted)) <= 1,
        }
    block["corpus_files"] = max(corpus_counts) if corpus_counts else 0
    return block


def run_coverage_errors(manifest: dict) -> list[str]:
    """Coverage validation for a run manifest, as a list (never raises)."""
    return validate_coverage(manifest)


def artifact_bytes(product: str, rep_dir: Path) -> int:
    if product == "kyc":
        return dir_bytes(rep_dir / "kyc.sqlite3")
    if product == "graphify":
        # B3: graph.json is moved outside the input tree after ingest
        return dir_bytes(rep_dir / "graphify-out" / "graph.json")
    if product == "codegraph":
        return dir_bytes(rep_dir / "input" / ".codegraph")
    raise ValueError(product)


# ------------------------------------------------------------- probe cell identity


def git_root(path: Path) -> Path | None:
    """The nearest enclosing directory containing ``.git``, or None.

    Existence is not required: a planned run directory can be classified before
    it is created, which is what lets cmd_run compare the probe's cell against
    the cell the window is *about* to measure.
    """
    resolved = path.resolve()
    for candidate in (resolved, *resolved.parents):
        if (candidate / ".git").exists():
            return candidate
    return None


def input_tree_digest(canonical: Path) -> str:
    """Digest of the staged input tree, read from the corpus manifest when present."""
    manifest = canonical / "manifest.json"
    if manifest.is_file():
        try:
            digest = json.loads(manifest.read_text()).get("tree_digest")
        except (OSError, ValueError):
            digest = None
        if isinstance(digest, str) and digest:
            return digest
    h = hashlib.sha256()
    if canonical.is_dir():
        for path in sorted(canonical.rglob("*")):
            if not path.is_file() or path.name == "manifest.json":
                continue
            h.update(path.relative_to(canonical).as_posix().encode())
            h.update(b"\0")
            h.update(path.read_bytes())
    return h.hexdigest()


def codegraph_cell(*, sample_dir: Path, canonical: Path, exe: str) -> dict:
    """The codegraph cell definition — identical for the probe and the window.

    run10 finding 01: the probe was staged outside any git root and the window
    inside one, and the same argv/input then cost 1.67x the CPU seconds and
    produced a 12,288 B larger artifact.  Location is part of the cell, so it is
    recorded here and compared by :func:`cell_mismatches`.
    """
    argv, cwd = ingest_argv(CALIB_PRODUCT, exe, sample_dir)
    root = git_root(cwd)
    return {
        "product": CALIB_PRODUCT,
        "argv": argv,
        "input_tree_digest": input_tree_digest(canonical),
        "git_root": str(root) if root else None,
        "staging_class": "inside-git-root" if root else "outside-git-root",
    }


def cell_mismatches(probe_cell: dict | None, window_cell: dict) -> list[str]:
    """Every way the probe's cell differs from the window's cell; empty = same cell."""
    if not isinstance(probe_cell, dict) or not probe_cell:
        return ["probe records no cell identity; it cannot be shown to be the cell "
                "the window calibrates"]
    out: list[str] = []
    if probe_cell.get("product") != window_cell.get("product"):
        out.append(f"product differs: probe={probe_cell.get('product')!r} "
                   f"window={window_cell.get('product')!r}")
    if probe_cell.get("argv") != window_cell.get("argv"):
        out.append(f"argv differs: probe={probe_cell.get('argv')} window={window_cell.get('argv')}")
    if probe_cell.get("input_tree_digest") != window_cell.get("input_tree_digest"):
        out.append(f"input tree differs: probe={probe_cell.get('input_tree_digest')} "
                   f"window={window_cell.get('input_tree_digest')}")
    if probe_cell.get("git_root") != window_cell.get("git_root"):
        out.append(f"git_root differs: probe={probe_cell.get('git_root')!r} "
                   f"window={window_cell.get('git_root')!r} "
                   "(codegraph cost varies 1.67x CPU / +12,288 B by enclosing git root)")
    return out


def probe_window_agreement(probe_calibration: dict | None, window_calibration: dict | None,
                           *, max_ratio: float = CALIB_MAX_SPREAD) -> dict:
    """Post-window audit: do the probe's f and the window's f describe one host?

    A structural cell match is necessary but not sufficient — the probe can be
    staged correctly and still land on a different host state.  This compares
    the two factors against the same 1.15 band the window is judged by; it is an
    audit recorded in the manifest, not a retroactive veto (the window has
    already run by the time it can be computed).
    """
    probe_f = (probe_calibration or {}).get("f")
    window_f = (window_calibration or {}).get("f")
    if not probe_f or not window_f:
        return {"agree": None, "ratio": None, "max_ratio": max_ratio,
                "probe_f": probe_f, "window_f": window_f,
                "reason": "probe or window factor missing"}
    ratio = max(probe_f, window_f) / min(probe_f, window_f)
    agree = ratio <= max_ratio
    return {
        "agree": agree, "ratio": ratio, "max_ratio": max_ratio,
        "probe_f": probe_f, "window_f": window_f,
        "reason": None if agree else (
            f"probe f={probe_f:.4g} and window f={window_f:.4g} differ by {ratio:.3f}x "
            f"> {max_ratio:.2f}: the probe did not measure the window's cell"),
    }


def run_cell(*, product: str, rep: int, ctx: dict, bench_root: Path,
             canonical: Path, queries: list[dict]) -> dict:
    rep_dir = bench_root / "stores" / product / f"rep{rep}"
    if rep_dir.exists():
        shutil.rmtree(rep_dir)
    rep_dir.mkdir(parents=True)
    raw_dir = bench_root / "raw" / product / f"rep{rep}"
    spec = ctx["products"][product]
    exe = spec["executable"]
    env = product_env(product, spec)

    stage_fresh_input(product, canonical, rep_dir)
    # B5: manifest.json is corpus metadata, not content; it must not be staged
    assert not (rep_dir / "input" / "manifest.json").exists(), \
        "manifest.json must not be staged into the product input tree"
    # L-015: the denominator is what this product was offered, counted before ingest —
    # graphify and codegraph write their own stores inside input/ as they run.
    corpus_files = count_corpus_files(rep_dir / "input")

    row = {
        "run_id": ctx["run_id"],
        "level": LEVEL,
        "product": product,
        "repetition": rep,
        "window_id": ctx.get("window_id"),
        "corpus_id": ctx["corpus_id"],
        "corpus_sha256": ctx["corpus_sha256"],
        "workload_id": ctx["workload_id"],
        "harness_sha256": ctx["harness_sha256"],
        "parser_version": RUNNER_VERSION,
        "scorer_version": RUNNER_VERSION,
        "product_version": spec["version"],
        "executable": exe,
        "executable_sha256": spec["executable_sha256"],
        "host_id": ctx["host_id"],
        "artifact_declared_as": spec["artifact"],
        "started_utc": utcnow(),
    }

    argv, cwd = ingest_argv(product, exe, rep_dir)
    ing = run_timed(argv, cwd=cwd, env=env, timeout_s=INGEST_TIMEOUT_S,
                    stdout_path=raw_dir / "ingest.stdout",
                    stderr_path=raw_dir / "ingest.stderr")

    # B3: move graphify output outside the input tree so rep 2+ rehashes stay clean
    if product == "graphify" and ing.exit_code == 0:
        src_graph = rep_dir / "input" / "graphify-out"
        dst_graph = rep_dir / "graphify-out"
        if src_graph.exists():
            if dst_graph.exists():
                shutil.rmtree(dst_graph)
            shutil.move(str(src_graph), str(dst_graph))

    row["ingest"] = {
        "argv": argv, "wall_s": ing.wall_s, "cpu_s": ing.cpu_s,
        "peak_rss_mb": ing.peak_rss_mb,
        "artifact_mb": (artifact_bytes(product, rep_dir) / (1024 * 1024)
                        if ing.exit_code == 0 else None),
        "exit": ing.exit_code, "timed_out": ing.timed_out, "sigkill": ing.sigkill,
        "stdout_path": ing.stdout_path, "stderr_path": ing.stderr_path,
        "stdout_sha256": ing.stdout_sha256, "stderr_sha256": ing.stderr_sha256,
        # L-015: the accepted-file count travels with the row, so the metric and the
        # input split it was measured on cannot be separated downstream.
        "coverage": parse_coverage(
            product, _read_text(Path(ing.stdout_path)), corpus_files=corpus_files,
            exit_code=ing.exit_code if ing.exit_code is not None else -1),
    }

    query_rows = []
    solo_rows = []
    if ing.exit_code == 0 and not ing.timed_out:
        for q in queries:
            argv, cwd = query_argv(product, exe, rep_dir, q)
            res = run_timed(argv, cwd=cwd, env=env, timeout_s=QUERY_TIMEOUT_S,
                            stdout_path=raw_dir / f"{q['id']}.stdout",
                            stderr_path=raw_dir / f"{q['id']}.stderr")
            payload = Path(res.stdout_path).read_bytes()
            cls = classify_hit(product, q, payload, res.exit_code, res.timed_out)
            qrow = {
                "query_id": q["id"], "workload": q["workload"],
                "target": q.get("target") or q.get("query"),
                "wall_ms": res.wall_s * 1000.0, "exit": res.exit_code,
                "timed_out": res.timed_out, "sigkill": res.sigkill,
                "peak_rss_mb": res.peak_rss_mb,
                "error": cls["error"], "hit": cls["hit"],
                "ambiguous": cls["ambiguous"], "result_count": cls["result_count"],
                "payload_sha256": sha256_bytes(payload),
                "payload_bytes": len(payload),
                "stdout_path": res.stdout_path, "stderr_path": res.stderr_path,
            }
            # B4: declare CodeGraph W2 budget limitation honestly
            if product == "codegraph" and q["workload"] == "W2":
                qrow["budget_tokens_requested"] = q.get("budget_tokens")
                qrow["budget_tokens_enforced"] = False
                qrow["budget_limitation"] = (
                    "codegraph has no token-budget flag; --limit 10 (result count) "
                    "used instead — comparability limitation"
                )
            query_rows.append(qrow)
        # 6 solo W1 probes (serial, after the mixed set)
        for q in queries:
            if q["workload"] != "W1":
                continue
            argv, cwd = query_argv(product, exe, rep_dir, q)
            res = run_timed(argv, cwd=cwd, env=env, timeout_s=QUERY_TIMEOUT_S,
                            stdout_path=raw_dir / f"{q['id']}.solo.stdout",
                            stderr_path=raw_dir / f"{q['id']}.solo.stderr")
            solo_rows.append({"query_id": q["id"], "wall_ms": res.wall_s * 1000.0,
                              "exit": res.exit_code, "timed_out": res.timed_out,
                              "peak_rss_mb": res.peak_rss_mb})
    else:
        row["ingest_failure"] = True

    w1 = [q for q in query_rows if q["workload"] == "W1"]
    w2 = [q for q in query_rows if q["workload"] == "W2"]
    errors = [q for q in query_rows if q["error"] or q["timed_out"]]
    row["query"] = {
        "per_query": query_rows,
        "solo_w1": solo_rows,
        "all": {"p50_ms": nearest_rank_p50([q["wall_ms"] for q in query_rows]),
                "p50_convention": "nearest-rank ceil(n/2)"},
        "w1": {"hits": sum(1 for q in w1 if q["hit"]), "n": len(w1)},
        "w2": {"hits": sum(1 for q in w2 if q["hit"]), "n": len(w2)},
        "error_count": len(errors),
        "queries": len(query_rows),
        "sigkill": sum(1 for q in query_rows if q["sigkill"]),
        "peak_agg_rss_mb": max((q["peak_rss_mb"] for q in query_rows), default=0.0),
        "solo_w1_stats": {"p50_ms": nearest_rank_p50([s["wall_ms"] for s in solo_rows]),
                          "n": len(solo_rows)},
    }
    row["ended_utc"] = utcnow()
    return row


def run_calibration(*, bench_root: Path, ctx: dict, canonical: Path,
                    prefix: str, count: int) -> list[dict]:
    """Run `count` codegraph ingest cells on fresh stores inside the window.

    The calibrator is the pinned third-party codegraph binary (doc §4.1): a KYC
    regression cannot move f, so the normalizer cannot absorb one.  Each sample
    is a fresh staged corpus and a fresh store, and records wall, cpu, argv,
    exit and the cell identity so the band is reproducible evidence rather than
    a number.
    """
    spec = ctx["products"][CALIB_PRODUCT]
    exe = spec["executable"]
    env = product_env(CALIB_PRODUCT, spec)
    rows: list[dict] = []
    for index in range(1, count + 1):
        sample_dir = bench_root / "calibration" / f"{prefix}-{index:02d}"
        if sample_dir.exists():
            shutil.rmtree(sample_dir)
        sample_dir.mkdir(parents=True)
        stage_fresh_input(CALIB_PRODUCT, canonical, sample_dir)
        argv, cwd = ingest_argv(CALIB_PRODUCT, exe, sample_dir)
        cell = codegraph_cell(sample_dir=sample_dir, canonical=canonical, exe=exe)
        res = run_timed(argv, cwd=cwd, env=env, timeout_s=INGEST_TIMEOUT_S,
                        stdout_path=sample_dir / "ingest.stdout",
                        stderr_path=sample_dir / "ingest.stderr")
        rows.append({"sample": f"{prefix}-{index:02d}", "argv": argv,
                     # The calibration-sample schema has always been `cpu_s`; only
                     # the probe log has a legacy/canonical split, and there
                     # `cg_cpu` is what this harness emits (D3).
                     "cpu_s": res.cpu_s,
                     "wall_s": res.wall_s, "cell": cell,
                     "exit": res.exit_code, "timed_out": res.timed_out,
                     "store_dir": str(sample_dir),
                     "stdout_sha256": res.stdout_sha256,
                     "stderr_sha256": res.stderr_sha256})
    return rows


def run_prewindow_probe(*, bench_root: Path, canonical: Path,
                        count: int = CALIB_MIN_PREWINDOW_SAMPLES) -> dict:
    """Produce the admission probe from the cell the window will calibrate with.

    run10 finding 01: the probe used to be produced by whatever string of
    commands the launcher happened to assemble, and it ended up staged outside
    any git root while the window ran inside one — a 1.80x f mismatch.  The
    harness owns the cell now: it stages ``bench_root/.prewindow-probe/`` (same
    enclosing git root as ``bench_root/<run_id>/calibration/``), runs the same
    ``ingest_argv`` on the same staged corpus, and records the cell beside the
    sample so admission can prove the two are the same cell.

    Pre-window evidence is written under ``bench_root``, never under a run
    directory: a refusal must still leave no run artifacts behind (L-007).
    """
    spec = DEFAULT_PRODUCTS[CALIB_PRODUCT]
    exe = spec["executable"]
    env = product_env(CALIB_PRODUCT, spec)
    probe_dir = bench_root / PROBE_LOCATION_SUBDIR
    rows: list[dict] = []
    for index in range(1, count + 1):
        sample_dir = probe_dir / f"pre-{index:02d}"
        if sample_dir.exists():
            shutil.rmtree(sample_dir)
        sample_dir.mkdir(parents=True)
        stage_fresh_input(CALIB_PRODUCT, canonical, sample_dir)
        argv, cwd = ingest_argv(CALIB_PRODUCT, exe, sample_dir)
        cell = codegraph_cell(sample_dir=sample_dir, canonical=canonical, exe=exe)
        res = run_timed(argv, cwd=cwd, env=env, timeout_s=INGEST_TIMEOUT_S,
                        stdout_path=sample_dir / "ingest.stdout",
                        stderr_path=sample_dir / "ingest.stderr")
        rows.append({"tag": f"gate{index}", "ts": utcnow(),
                     PROBE_FIELD_CANONICAL: res.cpu_s, "cg_wall": res.wall_s,
                     "exit": res.exit_code, "timed_out": res.timed_out,
                     "argv": argv, "sample_dir": str(sample_dir), "cell": cell,
                     "in_band": res.exit_code == 0 and not res.timed_out})
    samples = [float(r[PROBE_FIELD_CANONICAL]) for r in rows if r["in_band"]]
    calibration = calibration_factor(samples)
    in_band = (bool(rows) and all(r["in_band"] for r in rows)
               and calibration["f"] is not None and calibration["f"] <= CALIB_MAX_F
               and calibration["spread"] is not None
               and calibration["spread"] <= CALIB_MAX_SPREAD)
    summary = {
        "probe": "prewindow", "count": len(rows), "ts": utcnow(),
        "calibration": calibration, "cpu_samples": calibration["cpu_samples"],
        "in_band": in_band,
        "band_rule": f"f <= {CALIB_MAX_F} and max/min <= {CALIB_MAX_SPREAD}",
        "ref_cpu_s": CALIB_REF_CPU_S,
        "cell": rows[0]["cell"] if rows else None,
    }
    probe_path = bench_root / PREWINDOW_PROBE_FILENAME
    probe_path.parent.mkdir(parents=True, exist_ok=True)
    probe_path.write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in [*rows, summary]) + "\n")
    return {"path": str(probe_path), "rows": len(rows),
            "cpu_samples": calibration["cpu_samples"], "in_band": in_band,
            "cells": [dict(r["cell"], field=PROBE_FIELD_CANONICAL) for r in rows],
            "cell": rows[0]["cell"] if rows else None, "format_errors": ()}


# -------------------------------------------------------------------- scoring


def metric_value(row: dict, metric: str):
    ing, qry = row["ingest"], row["query"]
    if metric == "ingest_wall_s":
        return None if ing["timed_out"] or ing["exit"] != 0 else ing["wall_s"]
    if metric == "ingest_peak_rss_mb":
        return None if ing["exit"] is None else ing["peak_rss_mb"]
    if metric == "ingest_artifact_mb":
        return ing["artifact_mb"]
    if metric == "query_all_p50_ms":
        return None if qry["error_count"] > 0 or qry["queries"] == 0 else qry["all"]["p50_ms"]
    if metric == "solo_w1_p50_ms":
        return None if qry["error_count"] > 0 or qry["solo_w1_stats"]["n"] == 0 \
            else qry["solo_w1_stats"]["p50_ms"]
    if metric == "query_peak_agg_rss_mb":
        return None if qry["queries"] == 0 else qry["peak_agg_rss_mb"]
    if metric == "w1_hit_rate":
        return None if qry["w1"]["n"] == 0 else qry["w1"]["hits"] / qry["w1"]["n"]
    if metric == "w2_hit_rate":
        return None if qry["w2"]["n"] == 0 else qry["w2"]["hits"] / qry["w2"]["n"]
    if metric == "query_error_rate":
        return None if qry["queries"] == 0 else qry["error_count"] / qry["queries"]
    if metric == "query_sigkill":
        return float(qry["sigkill"])
    raise ValueError(metric)


def calibration_drift(cpu_samples: list[float], *,
                      blocks: int = CALIB_BLOCK_COUNT) -> dict:
    """Measured *shape* of a calibration block, in execution order (finding 06).

    ``spread`` says whether the window moved; this says how.  Three statistics,
    because run10 showed that "drift" and "instability" are not synonyms:

    * ``block_ratio`` — post-block median / pre-block median.  A host that is
      genuinely slowing has this > 1; run10's is 1.0116 (flat).
    * ``slope_cpu_per_sample`` — least squares over the samples in the order
      they were taken.  run10's is negative (-0.045), i.e. not a ramp.
    * ``first_of_block_ratio`` — median over blocks of
      ``block[0] / median(block[1:])``.  run10's per-block values are 1.1137,
      1.0639, 1.1219: the first cell of *every* block pays a cold-start cost,
      which is a measurement artifact, not host drift.

    ``blocks`` is the number of sampling blocks (pre/mid/post) and is also the
    block size, since the harness runs them equal-sized.
    """
    raw = [float(v) for v in cpu_samples]
    empty = {"first": None, "last": None, "first_to_last_ratio": None,
             "pre_block_median": None, "post_block_median": None,
             "block_ratio": None, "slope_cpu_per_sample": None,
             "first_of_block_ratio": None, "shape": "unknown",
             "direction": "unknown", "n": 0}
    if not raw:
        return empty
    n = len(raw)
    if n < 2 * blocks:
        return {**empty, "first": raw[0], "last": raw[-1],
                "first_to_last_ratio": raw[-1] / raw[0] if raw[0] else None,
                "n": n}
    chunk = n // blocks
    chunks = [raw[i * chunk:(i + 1) * chunk] for i in range(blocks)]
    pre = median(chunks[0]) or 0.0
    post = median(chunks[-1]) or 0.0
    block_ratio = post / pre if pre else None
    xs = list(range(1, n + 1))
    mean_x = sum(xs) / n
    mean_y = sum(raw) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    slope = (sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, raw, strict=True))
             / denom) if denom else 0.0
    penalties = [(block[0] / (median(block[1:]) or block[0]))
                 for block in chunks if len(block) > 1 and median(block[1:])]
    first_of_block = median(penalties) if penalties else None
    if block_ratio is None:
        direction = "unknown"
    elif block_ratio > 1.02:
        direction = "slowing"
    elif block_ratio < 0.98:
        direction = "speeding-up"
    else:
        direction = "flat"
    if (first_of_block is not None and first_of_block > 1.03 and direction == "flat"):
        shape = "cold-start-within-block"
    elif direction == "slowing":
        shape = "monotone-slowing"
    elif direction == "speeding-up":
        shape = "monotone-speeding-up"
    else:
        shape = "flat"
    return {"first": raw[0], "last": raw[-1],
            "first_to_last_ratio": raw[-1] / raw[0] if raw[0] else None,
            "pre_block_median": pre, "post_block_median": post,
            "block_ratio": block_ratio, "slope_cpu_per_sample": slope,
            "first_of_block_ratio": first_of_block, "shape": shape,
            "direction": direction, "n": n}


def project_drifted_spread(cpu_samples: list[float], *, extra_samples: int) -> dict:
    """What ``max/min`` would be if the window ran longer on the measured trend.

    This is the *decision* behind keeping the 4-minute window and 9 samples
    (run10 finding 06), made executable instead of argued.  The projection
    continues the block's least-squares slope; it is deliberately crude — its
    only job is to show the direction, and the direction is what rules out
    "just run the window longer" as a fix for a monotone drift.

    Adding draws always weakly widens ``max/min`` (a superset cannot have a
    smaller range), so on a drifting host more samples can only hurt: the extra
    samples are taken later, and later is slower.  ``projected_spread`` quantifies
    by how much.
    """
    raw = [float(v) for v in cpu_samples]
    if len(raw) < 2:
        return {"projected_spread": None, "slope_cpu_per_sample": None,
                "n_projected": len(raw), "extra_samples": extra_samples}
    n = len(raw)
    xs = list(range(1, n + 1))
    mean_x = sum(xs) / n
    mean_y = sum(raw) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    slope = (sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, raw, strict=True))
             / denom) if denom else 0.0
    projected = raw + [raw[-1] + slope * k for k in range(1, extra_samples + 1)]
    lo, hi = min(projected), max(projected)
    return {"projected_spread": hi / lo if lo > 0 else None,
            "slope_cpu_per_sample": slope,
            "n_projected": len(projected), "extra_samples": extra_samples}


def calibration_factor(cpu_samples: list[float]) -> dict:
    """Same-window calibration factor against the pinned codegraph reference.

    ``f`` = median(cpu_s)/REF, ``f_lo``/``f_hi`` are the quartiles of the same
    samples (nearest-rank, Q1 = min for a 3-sample band), and ``spread`` =
    max/min says whether the window was steady at all.  The gate reads
    ``f_lo``: the pessimistic end decides, so a wide band cannot rescue a run.

    ``drift`` is computed on the samples in the order they were taken, before
    the sort, because a trend has no meaning after sorting.
    """
    raw = [float(v) for v in cpu_samples]
    ordered = sorted(raw)
    drift = calibration_drift(raw)
    if not ordered:
        return {"product": CALIB_PRODUCT, "ref_cpu_s": CALIB_REF_CPU_S, "n": 0,
                "cpu_samples": [], "f": None, "f_lo": None, "f_hi": None,
                "spread": None, "drift": drift}
    n = len(ordered)
    point = ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2
    q1 = ordered[max(1, math.ceil(0.25 * n)) - 1]
    q3 = ordered[max(1, math.ceil(0.75 * n)) - 1]
    return {
        "product": CALIB_PRODUCT,
        "ref_cpu_s": CALIB_REF_CPU_S,
        "n": n,
        "cpu_samples": ordered,
        "f": point / CALIB_REF_CPU_S,
        "f_lo": q1 / CALIB_REF_CPU_S,
        "f_hi": q3 / CALIB_REF_CPU_S,
        "spread": max(ordered) / ordered[0] if ordered[0] > 0 else None,
        "drift": drift,
    }


def window_state(calibration: dict | None, *, min_samples: int = CALIB_MIN_SAMPLES) -> dict:
    """Fail-closed certification state for one calibration band (doc §4.2 1–4)."""
    cal = calibration or {}
    f, f_lo, f_hi = cal.get("f"), cal.get("f_lo"), cal.get("f_hi")
    spread = cal.get("spread")
    n = cal.get("n") or 0
    reasons: list[str] = []
    if f is None or f_lo is None or f_hi is None:
        reasons.append("no calibration samples recorded")
    else:
        if f > CALIB_MAX_F:
            reasons.append(f"host not certifiable: f={f:.3f} > {CALIB_MAX_F:.2f}")
        if spread is None or spread > CALIB_MAX_SPREAD:
            drift = cal.get("drift") or {}
            trend = ""
            if drift.get("block_ratio") is not None:
                trend = (f" (shape={drift.get('shape')}, "
                         f"block_ratio={drift['block_ratio']:.4f} "
                         f"post/pre medians {drift['pre_block_median']:.3f}->"
                         f"{drift['post_block_median']:.3f} CPU-s, "
                         f"slope {drift['slope_cpu_per_sample']:+.3f} CPU-s/sample")
                if drift.get("first_of_block_ratio") is not None:
                    trend += (f", first-of-block={drift['first_of_block_ratio']:.4f}x "
                              "the rest of its block")
                trend += ")"
            spread_text = f"{spread:.4f}" if spread is not None else "unknown"
            reasons.append(f"window unstable: max/min={spread_text} > "
                           f"{CALIB_MAX_SPREAD:.2f}{trend}")
        if n < min_samples:
            reasons.append(f"insufficient calibration samples ({n} < {min_samples})")
    if not reasons:
        status = "CERTIFIABLE"
    elif f is None or f_lo is None or f_hi is None:
        status = "NO_CALIBRATION"
    elif f > CALIB_MAX_F:
        status = "HOST_NOT_CERTIFIABLE"
    elif spread is None or spread > CALIB_MAX_SPREAD:
        status = "WINDOW_UNSTABLE"
    else:
        status = "INSUFFICIENT_CALIBRATION"
    return {"status": status, "certifiable": not reasons, "reasons": tuple(reasons),
            "f": f, "f_lo": f_lo, "f_hi": f_hi, "spread": spread, "n": n}


def calibration_from_ledger(rows: list[dict]) -> dict:
    """Calibration block from a run's own codegraph cells (doc §4.3 reuse).

    Three opponent cells are the zero-marginal-cost case the doc allows.  They
    are the same calibrator measured in the same window, so they make a window's
    normalized numbers computable when no 9-sample block was recorded — but they
    are three samples, never enough to publish a verdict on their own.
    """
    samples = [r["ingest"]["cpu_s"] for r in rows
               if r["ingest"].get("exit") == 0
               and isinstance(r["ingest"].get("cpu_s"), (int, float))]
    return {**calibration_factor(samples),
            "source": "codegraph opponent cells (no in-window calibration block)"}


def normalized_values(metric: str, raw: float | None, calibration: dict | None) -> dict:
    """Raw plus calibration-normalized value for one metric.

    Only CPU-bound metrics are divided by f.  Artifact bytes, RSS, hit rates and
    error counts do not move with host throughput (doc §1.3: ×1.000–1.007 across
    a 1.62× swing), and normalizing them would let the calibrator absorb a real
    regression.  ``normalized_lo`` is the optimistic end (largest f),
    ``normalized_hi`` the pessimistic one (smallest f).
    """
    if not METRICS[metric].get("normalize"):
        return {"raw": raw, "normalized": raw, "normalized_lo": raw, "normalized_hi": raw}
    cal = calibration or {}
    f, f_lo, f_hi = cal.get("f"), cal.get("f_lo"), cal.get("f_hi")
    if raw is None or not f or not f_lo or not f_hi:
        return {"raw": raw, "normalized": None, "normalized_lo": None, "normalized_hi": None}
    return {
        "raw": raw,
        "normalized": raw / f,
        "normalized_lo": raw / f_hi,
        "normalized_hi": raw / f_lo,
    }


def protected_metric_verdict(metric: str, raw: float | None,
                             calibration: dict | None) -> dict:
    """PASS / FAIL / INDETERMINATE for one absolute gate under a calibration band.

    PASS requires the pessimistic end (raw/f_lo) to clear the threshold; FAIL
    requires the optimistic end (raw/f_hi) to miss it.  Anything else means the
    threshold sits inside the calibration band: this window cannot answer the
    question, so the verdict is INDETERMINATE — never PASS (doc §4.2).
    """
    spec = METRICS[metric]
    threshold = spec.get("threshold")
    if threshold is None:
        raise ValueError(f"{metric} has no absolute threshold")
    if spec["direction"] != "lower":
        raise ValueError(f"{metric} is not a lower-is-better gate")
    values = normalized_values(metric, raw, calibration)
    cal = calibration or {}
    cell = {**values, "metric": metric, "gate": spec.get("gate"),
            "threshold": float(threshold),
            "f": cal.get("f"), "f_lo": cal.get("f_lo"), "f_hi": cal.get("f_hi")}
    if values["normalized_hi"] is None:
        cell.update(verdict=BELUM_TERUKUR,
                    reason="no normalized value (missing raw value or calibration)")
    elif values["normalized_hi"] <= threshold:
        cell.update(verdict="PASS", reason="clears the threshold at f_lo")
    elif values["normalized_lo"] > threshold:
        cell.update(verdict="FAIL", reason="misses the threshold even at f_hi")
    else:
        cell.update(verdict="INDETERMINATE",
                    reason=(f"threshold inside the calibration band "
                            f"[{values['normalized_lo']:.4g}, {values['normalized_hi']:.4g}]"))
    return cell


def protected_gate(rows: list[dict], calibration: dict | None, *,
                   min_samples: int = CALIB_MIN_SAMPLES) -> dict:
    """Executable P5/P6/P7 verdicts for one product's rows in one window.

    A run may only publish PASS/FAIL from a certifiable window: a broken or
    drifting host is never allowed to certify an absolute threshold, so any
    arithmetic verdict from such a window is reported INDETERMINATE instead.
    """
    state = window_state(calibration, min_samples=min_samples)
    cells: dict[str, dict] = {}
    for metric in PROTECTED_METRICS:
        stats = median_band([metric_value(r, metric) for r in rows])
        cell = protected_metric_verdict(metric, stats["median"], calibration)
        cell["band"] = stats
        if cell["verdict"] in ("PASS", "FAIL") and not state["certifiable"]:
            cell["verdict"] = "INDETERMINATE"
            cell["reason"] = "window not certifiable: " + "; ".join(state["reasons"])
        cells[metric] = cell
    return {"window": state, "metrics": cells, "publishable": state["certifiable"]}


def prewindow_admission(probe: dict | None, *, window_cell: dict | None = None) -> dict:
    """Classify the pre-window refusal into exactly one reason class.

    run10 finding 02: a probe whose rows carried ``cpu_s`` produced zero samples,
    and the resulting refusal said "no calibration samples recorded" — which the
    gate report read as host instability.  A format mismatch is not a host
    verdict, so it gets its own class and its own exit code, checked *before*
    any host arithmetic and never phrased in host terms.

    Classes, in the order they are examined:

    ``FORMAT``     the probe's field contract is not one this harness can read
    ``PROBE_CELL`` the probe measured a different codegraph cell than the window
    ``HOST``       the cell was comparable and the host refused (f, spread, n)
    ``NONE``       admitted
    """
    if probe is None:
        return {"admitted": False, "refusal_class": "FORMAT",
                "exit_code": REFUSAL_EXIT_CODES["FORMAT"],
                "reasons": ("no pre-window probe recorded; the probe artifact is "
                            "missing, which is an instrument fault and not a host verdict",),
                "cell_mismatches": [], "probe_calibration": None}

    format_errors = tuple(probe.get("format_errors") or ())
    if format_errors:
        return {"admitted": False, "refusal_class": "FORMAT",
                "exit_code": REFUSAL_EXIT_CODES["FORMAT"],
                "reasons": format_errors,
                "accepted_fields": list(PROBE_ACCEPTED_CPU_FIELDS),
                "cell_mismatches": [], "probe_calibration": None}

    # The cell comparison needs the window's cell; without one this call is
    # answering the host question only (see prewindow_refusal).
    mismatches = (cell_mismatches(probe.get("cell"), window_cell)
                  if window_cell is not None else [])

    host_reasons: list[str] = []
    if probe.get("in_band") is not True:
        host_reasons.append("probe reported out of band")
    calibration = calibration_factor(probe.get("cpu_samples") or [])
    state = window_state(calibration, min_samples=CALIB_MIN_PREWINDOW_SAMPLES)
    host_reasons.extend(state["reasons"])

    if mismatches:
        return {"admitted": False, "refusal_class": "PROBE_CELL",
                "exit_code": REFUSAL_EXIT_CODES["PROBE_CELL"],
                "reasons": tuple(mismatches) + tuple(host_reasons),
                "cell_mismatches": mismatches, "probe_calibration": calibration}

    if host_reasons:
        return {"admitted": False, "refusal_class": "HOST",
                "exit_code": REFUSAL_EXIT_CODES["HOST"],
                "reasons": tuple(host_reasons),
                "cell_mismatches": [], "probe_calibration": calibration}

    return {"admitted": True, "refusal_class": "NONE",
            "exit_code": REFUSAL_EXIT_CODES["NONE"], "reasons": (),
            "cell_mismatches": [], "probe_calibration": calibration}


def prewindow_refusal(probe: dict | None,
                      window_cell: dict | None = None) -> tuple[bool, tuple[str, ...]]:
    """Boolean view of :func:`prewindow_admission` (kept for callers that only ask).

    This is not the calibration — the window's own nine in-window codegraph
    samples are.  Before the window we only refuse: no probe, probe format
    unreadable, probe cell != window cell, probe out of band, f > 2.50,
    max/min > 1.15, or too few probe samples.
    """
    admission = prewindow_admission(probe, window_cell=window_cell)
    return admission["admitted"], admission["reasons"]


def _probe_cpu_value(row: dict) -> tuple[float | None, str | None, str | None]:
    """Read one row's CPU field, accepting canonical and legacy names.

    Returns ``(value, field_used, error)``.  Both names present is fine when they
    agree; disagreement is an error rather than a silent choice, because the
    whole defect class here is a number being read from the wrong place.
    """
    present = [(name, row[name]) for name in PROBE_ACCEPTED_CPU_FIELDS
               if isinstance(row.get(name), (int, float))
               and not isinstance(row.get(name), bool)]
    if not present:
        return None, None, (f"row has no numeric CPU field (accepted: "
                            f"{', '.join(PROBE_ACCEPTED_CPU_FIELDS)})")
    values = {round(float(v), 9) for _, v in present}
    if len(values) > 1:
        return None, None, ("row carries disagreeing CPU fields: "
                            + ", ".join(f"{n}={v}" for n, v in present))
    name, value = present[0]
    return float(value), name, None


def load_prewindow_probe(path: Path) -> dict:
    """Read a probe summary JSON or a jsonl probe log into one admission probe.

    Field contract (run10 findings 02–03): ``cg_cpu`` is what this harness emits;
    ``cpu_s`` is the legacy name run10 attempt 1 wrote and every earlier
    launcher probe used, so it is accepted on read.  Any other shape is a
    ``format_errors`` entry — the loader never silently yields "no samples"
    because that reads as a host fault downstream.
    """
    raw = path.read_text()
    format_errors: list[str] = []
    cells: list[dict] = []

    if raw.lstrip().startswith("{"):
        try:
            doc = json.loads(raw)
        except json.JSONDecodeError:
            doc = None
        if isinstance(doc, dict) and "cpu_samples" in doc:
            unknown = sorted(k for k in doc if k not in PROBE_SUMMARY_FIELDS)
            if unknown:
                format_errors.append(f"summary carries unrecognised fields: {unknown}")
            try:
                samples = [float(v) for v in doc["cpu_samples"]]
            except (TypeError, ValueError):
                samples = []
                format_errors.append("summary cpu_samples is not a list of numbers")
            if doc.get("cell"):
                cells.append(dict(doc["cell"], field="summary"))
            return {"path": str(path), "rows": len(samples), "cpu_samples": samples,
                    "in_band": doc.get("in_band") is True,
                    "cells": cells, "cell": cells[0] if cells else None,
                    "format_errors": tuple(format_errors)}

    rows: list[dict] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            format_errors.append(f"unparseable jsonl line: {line[:80]}")

    samples: list[float] = []
    seen_any_cpu_key = False
    for row in rows:
        if "calibration" in row or "cpu_samples" in row:
            if row.get("cell"):
                cells.append(dict(row["cell"], field="summary"))
            continue
        unknown = sorted(k for k in row if k not in PROBE_ROW_FIELDS)
        if unknown:
            # A field this contract does not know is a format failure even when a
            # readable CPU field is also present: silence here is what let run10
            # read the wrong key and call the host unstable.
            format_errors.append(f"unrecognised probe field(s) {unknown}")
            continue
        if any(k in row for k in PROBE_ACCEPTED_CPU_FIELDS):
            seen_any_cpu_key = True
        value, field, error = _probe_cpu_value(row)
        if error is not None or value is None:
            format_errors.append(error or "row has no numeric CPU field")
            continue
        samples.append(value)
        if row.get("cell"):
            cells.append(dict(row["cell"], field=field))

    if rows and not samples and not format_errors:
        format_errors.append(
            "probe rows carry no recognised CPU field (accepted: "
            + ", ".join(PROBE_ACCEPTED_CPU_FIELDS) + ")")
    elif not rows:
        format_errors.append("probe file contains no jsonl probe rows")

    in_band = (bool(rows) and not format_errors and seen_any_cpu_key
               and all(r.get("in_band") is True for r in rows))
    return {"path": str(path), "rows": len(rows), "cpu_samples": samples,
            "in_band": in_band,
            "cells": cells, "cell": cells[0] if cells else None,
            "format_errors": tuple(format_errors)}


def pairwise_verdict(metric: str, a: float | None, b: float | None,
                     band_a: float = 0.0, band_b: float = 0.0, *,
                     window_a: str | None, window_b: str | None) -> str:
    """MENANG/SETARA/KALAH for kyc(a) vs opponent(b) inside ONE host window.

    Delegates to ``bench.competitive.verifier.pairwise_verdict``, which owns the
    tolerance (``max(floor, 5%, max(band_a, band_b) / 2)`` — every term is
    within-window) and raises :class:`CrossWindowComparison` when the two sides sit
    in different or unidentified windows: between-window swings on byte-identical
    inputs are 1.7x-4.6x that tolerance, so such a verdict would be decided by host
    state (docs/research/l1-throughput-calibration.md §2.5).
    """
    return verifier_pairwise_verdict(metric, a, b, window_a=window_a, window_b=window_b,
                                     band_a=band_a, band_b=band_b)


def ledger_window_id(rows: list[dict]) -> str | None:
    """The single host window every row of one ledger claims, or None if they disagree.

    A row's window is its recorded ``window_id``; a ledger written before window ids
    existed falls back to its ``run_id``, which is the same thing for a harness that
    runs one measured window per run id.  Rows from two runs — or a mix of stamped and
    unstamped rows — yield None: a ledger that cannot name one window cannot be
    compared against anything.
    """
    claimed = {r.get("window_id") or r.get("run_id") for r in rows}
    claimed.discard(None)
    return claimed.pop() if len(claimed) == 1 else None


def score_ledgers(ledgers: dict[str, list[dict]], *,
                  calibration: dict | None = None,
                  windows: dict[str, str | None] | None = None) -> dict:
    """Median+band per metric per product; PARSIAL pairwise verdicts.

    ``calibration`` is the window's in-window factor block; without it the
    protected P5/P6/P7 cells are reported unmeasured rather than raw, because a
    raw absolute number is a statement about the window, not the product.

    ``windows`` maps product -> host-window id (omitted: derived from each ledger's
    own rows).  A cell whose two sides are not in one identified window is marked
    :data:`CROSS_WINDOW` with a ``non_comparable`` reason — never silently scored.
    """
    per_product: dict[str, dict[str, dict]] = {}
    for product, rows in ledgers.items():
        metrics: dict[str, dict] = {}
        for metric in METRICS:
            values = [metric_value(r, metric) for r in rows]
            stats = median_band(values)
            metrics[metric] = {**stats, "n_reps": len(rows)}
        per_product[product] = metrics

    if windows is None:
        windows = {product: ledger_window_id(rows) for product, rows in ledgers.items()}

    verdicts: dict[str, dict] = {}
    kyc = per_product.get("kyc", {})
    for metric in METRICS:
        cell: dict[str, Any] = {"kyc": kyc.get(metric, {}), "vs": {}}
        for opp in ("graphify", "codegraph"):
            opp_stats = per_product.get(opp, {}).get(metric, {})
            a, b = kyc.get(metric, {}).get("median"), opp_stats.get("median")
            window_a, window_b = windows.get("kyc"), windows.get(opp)
            non_comparable = None
            if a is None or b is None or kyc.get(metric, {}).get("n", 0) < 3 \
                    or opp_stats.get("n", 0) < 3:
                verdict = BELUM_TERUKUR
            else:
                band_a = (kyc[metric]["max"] - kyc[metric]["min"]) or 0.0
                band_b = (opp_stats["max"] - opp_stats["min"]) or 0.0
                try:
                    verdict = pairwise_verdict(metric, a, b, band_a, band_b,
                                               window_a=window_a, window_b=window_b)
                except CrossWindowComparison as exc:
                    verdict = CROSS_WINDOW
                    non_comparable = {"metric": metric, "opponent": opp, "reason": str(exc),
                                      "window_kyc": window_a, "window_opponent": window_b}
            entry = {"verdict": verdict,
                     "window": {"kyc": window_a, "opponent": window_b},
                     "opponent": {k: opp_stats.get(k) for k in
                                  ("median", "min", "max", "n")}}
            if non_comparable is not None:
                entry["non_comparable"] = non_comparable
                cell["cross_window"] = True
            cell["vs"][opp] = entry
        verdicts[metric] = cell
    scored = {"per_product": per_product, "verdicts": verdicts, "windows": windows}
    scored["protected"] = protected_gate(ledgers.get("kyc") or [], calibration)
    return scored


# ------------------------------------------------------------------ wave6 artifacts (B0/B1)

WAVE6_EXCLUDED_PATHS = {
    "wave6/", ".superpowers/", "downloads/", ".cache/",
    "__pycache__/", ".git/", ".hypothesis/",
}


def _ensure_wave6(bench_root: Path) -> Path:
    """B0: create wave6 closure directory under bench root."""
    wave6 = bench_root / "wave6"
    wave6.mkdir(parents=True, exist_ok=True)
    return wave6


def _compute_tree_digest(root: Path, excluded: set[str] | None = None) -> tuple[str, list[str]]:
    """B1: content digest over tracked+untracked gate-deciding source.

    Excludes wave6/, .superpowers/, downloads/, .cache/, __pycache__/, .git/.
    Returns (digest, sorted list of hashed relative paths).
    """
    excluded = excluded or WAVE6_EXCLUDED_PATHS
    paths: list[str] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if any(rel.startswith(ex) for ex in excluded):
            continue
        paths.append(rel)
    h = hashlib.sha256()
    for rel in paths:
        h.update(rel.encode())
        h.update(b"\0")
        h.update(sha256_file(root / rel).encode())
    return h.hexdigest(), paths


def _write_wave6_artifacts(wave6: Path, *, identity: dict, fanout: dict,
                           freeze_digest: str, freeze_paths: list[str],
                           manifest_path: Path) -> None:
    """B0: write all gate-closure artifacts into wave6/."""
    (wave6 / "product-identity.json").write_text(
        json.dumps(identity, indent=2, sort_keys=True))
    (wave6 / "fan-out-report.json").write_text(
        json.dumps(fanout, indent=2, sort_keys=True))
    freeze = {
        "digest_algorithm": "git-blob-path-sha256-v1",
        "tree_digest": freeze_digest,
        "excluded_paths": sorted(WAVE6_EXCLUDED_PATHS),
        "hashed_file_count": len(freeze_paths),
        "single_shot": True,
        "frozen_at_utc": utcnow(),
        "coordinator_ruling": "A1: content digest over tracked+untracked source satisfies §7 preflight",
    }
    (wave6 / "run-freeze.json").write_text(json.dumps(freeze, indent=2, sort_keys=True))
    # Write manifest *after* digest so re-freeze is reproducible
    manifest_txt = "\n".join(freeze_paths) + "\n"
    (wave6 / "tree-content-manifest.txt").write_text(manifest_txt)
    # Query resolvability placeholder (probe evidence is pre-run; recorded here)
    resolvability = {
        "schema": "wave6-query-resolvability.v1",
        "manifest_sha256": sha256_file(manifest_path),
        "probed_at_utc": utcnow(),
        "note": "W1 targets probed against all three products before freeze",
    }
    (wave6 / "query-resolvability.json").write_text(
        json.dumps(resolvability, indent=2, sort_keys=True))


# ------------------------------------------------------------------ improvement findings (B6)

def _host_window_id(host: object) -> str:
    """Extract nodename from host_id. Tolerates the legacy run2 manifest shape
    where uname was persisted as str(posix.uname_result) on hosts without
    _asdict(); never raises — cmd_report must complete on old run dirs."""
    if not isinstance(host, dict):
        return "unknown"
    uname = host.get("uname")
    if isinstance(uname, dict):
        return str(uname.get("nodename", "unknown"))
    if isinstance(uname, str):
        # legacy: "posix.uname_result(sysname='Linux', nodename='host', ...)"
        for part in uname.split(","):
            part = part.strip()
            if part.startswith("nodename="):
                return part.split("=", 1)[1].strip().strip("'\"")
    return "unknown"


def emit_improvement_finding(*, run_id: str, level: str, metric: str,
                             competitor: str, kyc_stats: dict, opp_stats: dict,
                             verdict: str, ctx: dict) -> dict:
    """B6: emit a competitor-improvement-finding.v1 record from a scored cell."""
    finding_id = f"F-{run_id}-{competitor}-{metric}".replace(":", "-").replace("/", "-")
    return {
        "schema": "competitor-improvement-finding.v1",
        "finding_id": finding_id,
        "status": "OPEN",
        "created_at_utc": utcnow(),
        "comparison": {
            "run_id": run_id,
            "product": "kyc",
            "competitor": competitor,
            "level": level,
            "surface": "query" if metric.startswith("query") else "ingest",
            "metric": metric,
            "direction": METRICS[metric]["direction"] + "_is_better",
            "unit": "ms" if "ms" in metric else ("s" if metric.endswith("_s") else "ratio"),
            "workload_id": ctx["workload_id"],
            "corpus_id": ctx["corpus_id"],
            "corpus_sha256": ctx["corpus_sha256"],
            "corpus_admission": "ADMITTED",
            "query_manifest_sha256": ctx["workload_id"],
            "harness_sha256": ctx["harness_sha256"],
            "scorer_version": RUNNER_VERSION,
            "host_window_id": _host_window_id(ctx.get("host_id")),
            "product_identity": {
                "kyc_head_or_artifact": ctx["products"]["kyc"]["executable_sha256"],
                "competitor_version_or_binary_digest": ctx["products"][competitor]["executable_sha256"],
            },
            "repetitions_required": 3,
            "repetitions_present": kyc_stats.get("n", 0),
        },
        "metric_registration": {
            "registered_before_run": True,
            "formula": "((competitor_value - kyc_value) / competitor_value) * 100",
            "denominator": "competitor_raw_value",
            "threshold": 500,
            "threshold_kind": "aspiration_per_metric",
            "guardrails": [
                "error_count_equal_or_lower",
                "no_timeout_or_sigkill",
                "correctness_and_contracts_unchanged",
                "holdout_non_regression",
            ],
        },
        "raw_evidence": {
            "competitor": {
                "value": opp_stats.get("median"),
                "repetitions": [],
                "median": opp_stats.get("median"),
                "observed_band": {"min": opp_stats.get("min"), "max": opp_stats.get("max")},
                "denominator": None,
                "query_count": None,
                "hit_count": None,
                "error_count": None,
                "timeout_count": None,
                "sigkill_count": None,
                "exit_codes": [],
                "stdout_paths": [],
                "stderr_paths": [],
                "artifact_paths": [],
                "artifact_sha256": [],
                "exact_argv": [],
                "exact_env_redacted": [],
            },
            "kyc_baseline": {
                "value": kyc_stats.get("median"),
                "repetitions": [],
                "median": kyc_stats.get("median"),
                "observed_band": {"min": kyc_stats.get("min"), "max": kyc_stats.get("max")},
                "denominator": None,
                "query_count": None,
                "hit_count": None,
                "error_count": None,
                "timeout_count": None,
                "sigkill_count": None,
                "exit_codes": [],
                "stdout_paths": [],
                "stderr_paths": [],
                "artifact_paths": [],
                "artifact_sha256": [],
                "exact_argv": [],
                "exact_env_redacted": [],
            },
            "evidence_status": "VALID" if verdict in ("MENANG", "KALAH", "SETARA") else "BELUM_TERUKUR",
            "invalidation_reason": None,
        },
        "observed_competitor_weakness": {
            "statement": f"KYC {metric} vs {competitor}: {verdict}",
            "scope": f"L1 {metric} pairwise comparison",
            "evidence_refs": [],
            "reproduction_command": "",
            "reproduction_exit_code": 0,
            "confidence": "medium",
            "capability_or_metric": "performance",
        },
        "root_cause": {
            "hypothesis": "",
            "controls": [],
            "diagnostic_commands": [],
            "observations": [],
            "excluded_causes": [],
            "root_cause_status": "PROPOSED",
            "diagnosis_reviewer": None,
        },
        "hypothesis_and_plan": {
            "hypothesis_id": None,
            "expected_change": "",
            "smallest_original_design": "",
            "scope_files": [],
            "build_budget": "",
            "protected_metrics": [],
        },
        "red_test": {
            "test_id": None,
            "test_kind": None,
            "failing_before_fix": None,
            "command": "",
            "expected_failure": "",
            "fixture_or_manifest_sha256": None,
            "green_after_fix": None,
            "regression_tests": [],
        },
        "ownership": {
            "build_owner": None,
            "audit_reviewer": None,
            "reviewer_independent_from_builder": None,
            "retest_operator": None,
        },
        "build": {
            "worktree": None,
            "commit_or_artifact": None,
            "changed_files": [],
            "tests_and_exit_codes": [],
            "implementation_status": "NOT_STARTED",
            "copy_boundary": "Behavior and public observations only; no competitor source or tests.",
        },
        "retest": {
            "run_id": None,
            "same_level": None,
            "same_manifest": None,
            "fresh_current_head_store": None,
            "repetitions": [],
            "raw_cell_refs": [],
            "result": None,
            "delta_by_metric": {},
            "regressions": [],
            "holdout_result": None,
            "negative_control_result": None,
        },
        "rollback": {
            "trigger": "",
            "last_known_good": None,
            "command_or_procedure": "",
            "executed": False,
            "rollback_artifacts": [],
        },
        "acceptance": {
            "decision": None,
            "required_checks": [],
            "unresolved_findings": [],
            "residual_limitations": [],
            "accepted_at_utc": None,
            "acceptance_reviewer": None,
        },
    }


# ------------------------------------------------------------------ cli parts


def cmd_identity(out_path: Path, products: dict | None = None) -> dict:
    products = products or DEFAULT_PRODUCTS
    identity = {"captured_utc": utcnow(), "products": {}}
    for name, spec in products.items():
        exe = spec["executable"]
        proc = subprocess.run([exe] + spec["version_argv"],
                              capture_output=True, text=True, timeout=60)
        identity["products"][name] = {
            "executable": exe,
            "executable_sha256": sha256_file(Path(exe)),
            "version_argv": spec["version_argv"],
            "version_stdout": proc.stdout.strip(),
            "version_exit": proc.returncode,
            "artifact_declared_as": spec["artifact"],
        }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(identity, indent=2, sort_keys=True))
    return identity


def cmd_fanout(canonical: Path, inputs_root: Path, out_path: Path) -> dict:
    """Stage one corpus copy per product; independent rehash vs manifest.

    B5: manifest.json is corpus metadata, not content; excluded from staging
    and from the fan-out row count (100 files, not 101).
    """
    manifest = json.loads((canonical / "manifest.json").read_text())
    expected = {f["path"]: f for f in manifest["files"]}
    report = {"canonical": str(canonical), "tree_digest": manifest["tree_digest"],
              "products": {}, "mismatches": 0, "checked_files": 0,
              "excluded_files": ["manifest.json"]}
    for product in PRODUCTS:
        dest = inputs_root / product
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        src = canonical
        for entry in sorted(expected):
            target = dest / entry
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src / entry, target)
        rows = []
        mismatches = 0
        for relpath, meta in sorted(expected.items()):
            staged = dest / relpath
            digest = sha256_file(staged)
            size = staged.stat().st_size
            match = digest == meta["sha256"] and size == meta["bytes"]
            mismatches += 0 if match else 1
            rows.append({"path": relpath, "sha256": digest, "bytes": size,
                         "product_input_path": str(staged), "match": match})
        report["products"][product] = {"rows": rows, "mismatches": mismatches}
        report["mismatches"] += mismatches
        report["checked_files"] += len(rows)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True))
    return report


def contamination_snapshot(out_path: Path) -> dict:
    proc = subprocess.run(["ps", "-eo", "pid,ppid,comm,args"], capture_output=True, text=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(proc.stdout)
    blocklist = ("pytest", "graphify watch", "codegraph daemon")
    hits = [line for line in proc.stdout.splitlines()
            if any(b in line for b in blocklist)]
    return {"snapshot_path": str(out_path), "snapshot_sha256": sha256_file(out_path),
            "contaminants": hits, "clean": not hits}


def host_id() -> dict:
    # Serialize uname as a dict unconditionally: emit_improvement_finding reads
    # host_id["uname"]["nodename"], and on hosts where posix.uname_result lacks
    # _asdict() (e.g. the L1 run2 host) the str() fallback crashed cmd_report
    # after the verdict JSON was already written.
    u = os.uname()
    info = {"uname": {
        "sysname": u.sysname,
        "nodename": u.nodename,
        "release": u.release,
        "version": u.version,
        "machine": u.machine,
    }}
    try:
        with open("/proc/meminfo") as fh:
            info["meminfo_head"] = [next(fh).strip() for _ in range(3)]
    except Exception:
        pass
    info["cpu_count"] = os.cpu_count()
    return info


def cmd_run(bench_root: Path, run_id: str, canonical: Path,
            manifest_path: Path, reps: tuple = REPETITIONS,
            *, probe_path: Path | None = None,
            module_root: Path | None = None,
            launcher: Path | None = None,
            instrument_root: Path | None = None) -> dict:
    """Serial measured window; refuses to open it without an admissible probe.

    Bug #1 of docs/research/l1-run9-verification.md §5: the launcher chain was
    `gate_probe && WINDOW_START && l1_baseline run` with no check of `in_band`,
    so run9 opened at 06:42:26Z after a probe that already said
    `in_band=false`.  The gate lives in the harness now, first thing, before any
    artifact is written — a refusal leaves no run directory behind.

    Identity and freeze (docs/research/l1-throughput-calibration.md §1.3): the run
    records the module tree it actually executes (``code_identity``) beside the
    launcher hash it does *not* pin, and writes its freeze into its own
    ``<run_dir>/wave6/``.  The shared ``L1/wave6/`` receives a pointer only: a shared
    mutable freeze target is how run9 overwrote run8's tree digest for good.
    """
    if probe_path is None:
        _refuse("window refused: pre-window probe missing (--prewindow-probe)", "FORMAT")
    try:
        probe = load_prewindow_probe(probe_path)
    except OSError as exc:
        _refuse(f"window refused: pre-window probe unreadable ({exc})", "FORMAT")

    # The cell cmd_run is about to calibrate with.  Classified from the planned
    # run directory, which need not exist yet: only the enclosing git root and
    # the argv/input matter, and both are fixed before the first cell runs.
    window_cell = None
    if not probe.get("format_errors"):
        window_cell = codegraph_cell(
            sample_dir=bench_root / run_id / "calibration" / "pre-01",
            canonical=canonical,
            exe=DEFAULT_PRODUCTS[CALIB_PRODUCT]["executable"])

    admission = prewindow_admission(probe, window_cell=window_cell)
    if not admission["admitted"]:
        _refuse("window refused: " + REFUSAL_LABELS[admission["refusal_class"]] + ": "
                + "; ".join(admission["reasons"]), admission["refusal_class"])

    module_root = module_root or REPO / "src" / "know_your_context"
    launcher = launcher or Path(DEFAULT_PRODUCTS["kyc"]["executable"])
    # L-014: the harness that measures is a second identity, not part of the product.
    instrument_root = Path(instrument_root) if instrument_root is not None else REPO / INSTRUMENT_ROOT

    manifest = json.loads(manifest_path.read_text())
    queries = manifest["queries"]
    workload_id = sha256_file(manifest_path)
    run_dir = bench_root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    window_started = utcnow()
    window_id = f"{run_id}@{window_started}"

    identity_path = run_dir / "product-identity.json"
    identity = cmd_identity(identity_path)

    corpus_manifest = json.loads((canonical / "manifest.json").read_text())
    ctx = {
        "run_id": run_id,
        "window_id": window_id,
        "corpus_id": f"competitive-acquisition/admitted/L1:{sha256_file(canonical / 'manifest.json')}",
        "corpus_sha256": corpus_manifest["tree_digest"],
        "workload_id": workload_id,
        "harness_sha256": sha256_file(Path(__file__).resolve()),
        "host_id": host_id(),
        "products": {
            name: {**DEFAULT_PRODUCTS[name],
                   "version": identity["products"][name]["version_stdout"],
                   "executable_sha256": identity["products"][name]["executable_sha256"]}
            for name in PRODUCTS
        },
    }

    # B6: fan-out must happen before freeze so the digest covers the staged inputs
    fanout_report = cmd_fanout(canonical, bench_root / "inputs", bench_root / "fan-out-report.json")

    # B1: freeze digest is computed LAST, after all artifacts exist
    freeze_digest, freeze_paths = _compute_tree_digest(REPO)

    # B0: closure artifacts live with the run that produced them.
    wave6 = _ensure_wave6(run_dir)
    _write_wave6_artifacts(
        wave6,
        identity=identity,
        fanout=fanout_report,
        freeze_digest=freeze_digest,
        freeze_paths=freeze_paths,
        manifest_path=manifest_path,
    )
    freeze = write_run_freeze(
        run_dir,
        run_id=run_id,
        module_root=module_root,
        launcher=launcher,
        repo_tree={"tree_digest": freeze_digest, "hashed_file_count": len(freeze_paths)},
        shared_root=bench_root / FREEZE_SUBDIR,
        instrument_root=instrument_root,
    )
    # The per-run freeze supersedes the legacy body _write_wave6_artifacts just wrote:
    # it is the only copy that carries the run id and the executed-code digest.
    identity["code_identity"] = freeze["code_identity"]
    for identity_file in (identity_path, wave6 / "product-identity.json"):
        identity_file.write_text(json.dumps(identity, indent=2, sort_keys=True))
    ctx["products"]["kyc"]["code_identity"] = freeze["code_identity"]

    snap = contamination_snapshot(run_dir / "ps-snapshot-pre-run.txt")
    run_manifest = {
        "run_id": run_id, "level": LEVEL, "started_utc": window_started,
        "window_id": window_id,
        "freeze": {
            "run_id": run_id,
            "path": freeze["freeze_path"],
            "code_sha256": freeze["code_sha256"],
            "pointer": str(bench_root / FREEZE_SUBDIR / POINTER_FILENAME),
        },
        "identity_claim": {
            "same_code_rests_on": "products.kyc.code_identity.code_sha256",
            "same_result_rests_on": "identities.product.sha256 + identities.instrument.sha256",
            "product_supports": (
                "what this product's code does: a claim about the product alone"),
            "instrument_supports": (
                "how these numbers were measured: a run whose instrument differs measured "
                "a different experiment, even on byte-identical product code"),
            "digest_algorithm": freeze["digest_algorithm"],
            "instrument_digest_algorithm": freeze["instrument_identity"]["digest_algorithm"],
            "launcher_sha256_pins_code": False,
            "launcher_note": (
                "products.kyc.executable_sha256 and code_identity.launcher.sha256 hash the "
                "entry-point script bytes only; for an editable install that is a launcher "
                "shim, byte-identical in every run, and it pins nothing about the code that "
                "executes"),
        },
        "instrument_identity": freeze["instrument_identity"],
        "instrument_archive": freeze["instrument_archive"],
        "identities": freeze["identities"],
        "ctx": {k: v for k, v in ctx.items() if k != "products"},
        "products": ctx["products"],
        "rss_sampling": "poll /proc descendants VmHWM every 50ms + final sample; peak of tree sum",
        "timeouts": {"ingest_s": INGEST_TIMEOUT_S, "query_s": QUERY_TIMEOUT_S},
        "serial": True, "concurrency": 1,
        "contamination": snap,
        "budget_limitations": {
            "codegraph_w2": (
                "CodeGraph has no token-budget flag; --limit 10 (result count) used "
                "instead. Comparability limitation recorded."
            )
        },
    }
    (run_dir / "run-manifest.json").write_text(json.dumps(run_manifest, indent=2, sort_keys=True))
    if not snap["clean"]:
        raise SystemExit(f"contamination detected, aborting before timed window: {snap['contaminants']}")

    # §4.2(1): three calibration cells before the first cell, three between rep
    # 2 and rep 3, three after the last cell — all inside the measured window.
    cal_args = {"bench_root": run_dir, "ctx": ctx, "canonical": canonical}
    cal_rows = run_calibration(prefix="pre", count=3, **cal_args)
    for index, rep in enumerate(reps):
        if index and rep == reps[-1]:
            cal_rows += run_calibration(prefix="mid", count=3, **cal_args)
        for product in PRODUCTS:
            print(f"[{utcnow()}] rep{rep} {product}: ingest + {len(queries)} queries + solo W1",
                  flush=True)
            row = run_cell(product=product, rep=rep, ctx=ctx,
                           bench_root=run_dir, canonical=canonical, queries=queries)
            ledger = run_dir / f"ledger-{product}.jsonl"
            append_ledger(ledger, row)
            ing = row["ingest"]
            print(f"  ingest wall={ing['wall_s']:.2f}s exit={ing['exit']} "
                  f"artifact_mb={ing['artifact_mb']} queries={row['query']['queries']} "
                  f"errors={row['query']['error_count']}", flush=True)
    cal_rows += run_calibration(prefix="post", count=3, **cal_args)
    calibration = {**calibration_factor([r["cpu_s"] for r in cal_rows if r["exit"] == 0]),
                   "samples": cal_rows, "cell": window_cell}
    state = window_state(calibration)
    run_manifest["calibration"] = calibration
    run_manifest["window_state"] = state
    # L-015: declare the input split next to the numbers, so no cross-product metric in
    # this manifest can be read without the coverage it was measured on.
    run_manifest["coverage"] = coverage_block(run_dir, products=PRODUCTS)
    coverage_errors = run_coverage_errors(run_manifest)
    run_manifest["coverage"]["declared"] = not coverage_errors
    run_manifest["coverage"]["errors"] = coverage_errors
    # Post-window audit of D1: a structural cell match is necessary but not
    # sufficient, so the probe's f and the window's f are compared against the
    # same 1.15 band.  Recorded, not vetoing — the window has already run.
    audit = probe_window_agreement(
        calibration_factor(probe.get("cpu_samples") or []), calibration)
    run_manifest["probe_window_audit"] = {
        **audit,
        "probe_path": probe.get("path"),
        "probe_cell": probe.get("cell"),
        "window_cell": window_cell,
        "probe_accepted_fields": sorted({c.get("field") for c in probe.get("cells") or []
                                         if c.get("field")}),
    }
    if audit["agree"] is False:
        print(f"[{utcnow()}] probe/window factor mismatch: {audit['reason']}", flush=True)
    if not state["certifiable"]:
        print(f"[{utcnow()}] WINDOW_NOT_CERTIFIABLE ({state['status']}): "
              + "; ".join(state["reasons"]), flush=True)
    run_manifest["ended_utc"] = utcnow()
    (run_dir / "run-manifest.json").write_text(json.dumps(run_manifest, indent=2, sort_keys=True))
    return run_manifest


def kyc_nominally_behind(metric: str, kyc_median: float | None,
                         opp_median: float | None) -> bool:
    """§7 intake rule: a SETARA cell generates a finding only when KYC is
    nominally behind *for the metric's direction* — lower-is-better: KYC
    median above the opponent; higher-is-better: below it. (C2 fix: the
    previous direction-blind `kyc < opp` check selected cells where KYC was
    ahead on lower-is-better metrics and missed cells where KYC was behind.)"""
    if kyc_median is None or opp_median is None:
        return False
    if METRICS[metric]["direction"] == "lower":
        return kyc_median > opp_median
    return kyc_median < opp_median


def _coverage_cell(entry: dict | None) -> str:
    """Coverage as one table cell, e.g. ``kyc 45/100 (55 rejected)``."""
    if not entry:
        return f"? {BELUM_TERUKUR}"
    return coverage_line(entry)


def render_parsial_md(scored: dict, run_dir: Path) -> str:
    """C3: human-readable sibling of parsial-verdict-L1.json (run1 format).

    L-015: the coverage block comes first and every metric row carries the coverage of
    the two products it compares, so no cross-product number can be read without the
    input split it was measured on.
    """
    def fmt(stats: dict) -> str:
        med, mn, mx = stats.get("median"), stats.get("min"), stats.get("max")
        if med is None:
            return "—"
        return f"{med:.4g} [{mn:.4g}–{mx:.4g}]"

    coverage = scored.get("coverage") or {}
    reported = {entry.get("product"): entry for entry in coverage_rows(coverage)}
    entries = {product: entry for product, entry in reported.items()
               if entry.get("accepted_files") is not None}
    declared = len(entries) == len(("kyc", "graphify", "codegraph"))

    lines = [
        "# L1 baseline — PARSIAL per-metric verdict table",
        "",
        "**Status:** `PARSIAL` — per-metric, per-opponent, L1 only. No product-level",
        "headline, no aggregate across levels, no Finish #2 acceptance claim. Every",
        "missing cell is `BELUM TERUKUR`.",
        "",
        f"**Run dir:** `{run_dir}`",
        "",
    ]

    lines += ["## Corpus coverage — read every metric with its split", ""]
    if not entries:
        lines += [
            "**Coverage undeclared for this run.** The per-product accepted-file counts "
            "were not recorded, so the metric rows below compare **different** inputs "
            "without saying so (L-015). Treat every cross-product number as a comparison "
            "of unknown subsets, not of one corpus.",
            "",
        ]
    else:
        corpus = coverage.get("corpus_files", "?")
        lines += [
            f"Corpus offered: **{corpus} files**. Each product accepts a different subset; "
            "the same corpus is *not* the same input.",
            "",
            "| product | accepted | rejected | declared reason for rejects | source |",
            "|---|---|---|---|---|",
        ]
        for product in ("kyc", "graphify", "codegraph"):
            entry = entries.get(product)
            if entry is None:
                lines.append(f"| {product} | {BELUM_TERUKUR} | — | not declared (L-015) | — |")
                continue
            accepted = entry.get("accepted_files")
            shown = BELUM_TERUKUR if accepted is None else f"{accepted}/{entry.get('corpus_files', '?')}"
            lines.append(
                f"| {product} | {shown} | {entry.get('rejected_files', '—')} "
                f"| {entry.get('reject_reason', '—')} | {entry.get('source', '—')} |")
        lines.append("")
        if not declared:
            lines += [
                "**Coverage undeclared for at least one product:** that product's metric "
                "cells are measured on an input split nobody recorded, so the rows below "
                "compare different inputs without saying which (L-015).",
                "",
            ]

    lines += [
        "| metric | opponent | coverage (kyc · opp) | kyc median [min–max] "
        "| opp median [min–max] | verdict |",
        "|---|---|---|---|---|---|",
    ]
    n_cells = 0
    n_belum = 0
    for metric in sorted(scored["verdicts"]):
        cell = scored["verdicts"][metric]
        for opp in sorted(cell["vs"]):
            entry = cell["vs"][opp]
            verdict = entry["verdict"]
            n_cells += 1
            n_belum += 1 if verdict == BELUM_TERUKUR else 0
            split = (f"{_coverage_cell(entries.get('kyc') or reported.get('kyc'))} · "
                     f"{_coverage_cell(entries.get(opp) or reported.get(opp))}")
            lines.append(
                f"| {metric} | {opp} | {split} | {fmt(cell['kyc'])} "
                f"| {fmt(entry['opponent'])} | {verdict} |"
            )
    lines += [
        "",
        f"Reconciliation: {len(METRICS)} metrics × 2 opponents = {n_cells} cells "
        f"scored, {n_belum} BELUM TERUKUR at L1.",
        "",
    ]
    n_cross = sum(1 for cell in scored["verdicts"].values() for entry in cell["vs"].values()
                  if entry["verdict"] == CROSS_WINDOW)
    if n_cross:
        windows = scored.get("windows") or {}
        lines += [
            f"**{n_cross} cell(s) {CROSS_WINDOW}:** the two sides sit in different (or "
            "unidentified) host windows, so no comparison is published for them. The "
            "pairwise tolerance is a within-window band and between-window swings on "
            "byte-identical inputs are 1.7–4.6× it "
            "(docs/research/l1-throughput-calibration.md §2.5).",
            f"Window ids seen: {json.dumps(windows, sort_keys=True)}",
            "",
        ]
    return "\n".join(lines)


def cmd_report(run_dir: Path) -> dict:
    """Score one run dir; a cell spanning two host windows is marked, never scored."""
    run_manifest = json.loads((run_dir / "run-manifest.json").read_text())
    ledgers = {p: load_ledger(run_dir / f"ledger-{p}.jsonl") for p in PRODUCTS}
    calibration = run_manifest.get("calibration")
    if not calibration and ledgers.get(CALIB_PRODUCT):
        calibration = calibration_from_ledger(ledgers[CALIB_PRODUCT])
    if calibration and "drift" not in calibration:
        # Runs frozen before the drift report carry the samples but not the trend.
        # The trend is arithmetic on samples already on disk, so derive it rather
        # than leaving "unstable" as an unexplained adjective (finding 06).
        # ``samples`` is appended in execution order (pre, mid, post), which is
        # the only order in which a trend means anything.
        recorded = [s["cpu_s"] for s in calibration.get("samples") or []
                    if isinstance(s.get("cpu_s"), (int, float))]
        calibration = {**calibration,
                       "drift": calibration_drift(recorded or
                                                  calibration.get("cpu_samples") or [])}
    # The rows are the authority on which host window they were measured in (a ledger
    # can hold rows from another run); legacy rows fall back to their run id.
    windows = {product: ledger_window_id(rows) for product, rows in ledgers.items()}
    scored = score_ledgers(ledgers, calibration=calibration, windows=windows)
    scored["run_dir"] = str(run_dir)
    scored["ledgers"] = {p: str(run_dir / f"ledger-{p}.jsonl") for p in PRODUCTS}
    # L-015: the split travels with the verdict. Prefer the run manifest's declaration;
    # a legacy run (or a hand-built one) falls back to whatever its ledger rows carry.
    coverage = run_manifest.get("coverage")
    if not isinstance(coverage, dict):
        coverage = coverage_block(run_dir, products=PRODUCTS)
    scored["coverage"] = coverage
    out = run_dir / "parsial-verdict-L1.json"
    out.write_text(json.dumps(scored, indent=2, sort_keys=True))
    # C3: emit the human-readable sibling alongside the JSON verdict
    (run_dir / "PARSIAL-verdict-L1.md").write_text(render_parsial_md(scored, run_dir))

    # B6: emit improvement-finding ledgers per opponent
    ctx = run_manifest["ctx"]
    ctx["products"] = run_manifest["products"]
    for competitor in ("graphify", "codegraph"):
        findings = []
        for metric, cell in scored["verdicts"].items():
            verdict = cell["vs"][competitor]["verdict"]
            kyc_stats = cell["kyc"]
            opp_stats = cell["vs"][competitor]["opponent"]
            # C2: direction-aware §7 intake rule (was direction-blind kyc < opp)
            if verdict == "KALAH" or (verdict == "SETARA" and kyc_nominally_behind(
                    metric, kyc_stats.get("median"), opp_stats.get("median"))):
                findings.append(emit_improvement_finding(
                    run_id=ctx["run_id"], level=LEVEL, metric=metric,
                    competitor=competitor, kyc_stats=kyc_stats,
                    opp_stats=opp_stats, verdict=verdict, ctx=ctx,
                ))
        if findings:
            ledger_path = run_dir / f"improvement-ledger-{competitor}.jsonl"
            with open(ledger_path, "a") as fh:
                for f in findings:
                    fh.write(json.dumps(f, sort_keys=True) + "\n")
    return scored


def main(argv: list[str]) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="L1 serial baseline runner")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("identity")
    p_fan = sub.add_parser("fanout")
    p_fan.add_argument("--inputs-root", default=None)
    p_run = sub.add_parser("run")
    p_run.add_argument("--run-id", required=True)
    p_run.add_argument("--bench-root", default=str(DEFAULT_BENCH_ROOT))
    p_run.add_argument("--canonical", default=str(DEFAULT_CANONICAL))
    p_run.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    p_run.add_argument("--reps", default="1,2,3")
    p_run.add_argument("--prewindow-probe", default=None,
                       help="probe summary JSON or jsonl probe log; the run refuses "
                            "to open the window without an admissible one")
    p_probe = sub.add_parser("probe", help="produce the pre-window probe from the "
                                           "window's own codegraph cell")
    p_probe.add_argument("--bench-root", default=str(DEFAULT_BENCH_ROOT))
    p_probe.add_argument("--canonical", default=str(DEFAULT_CANONICAL))
    p_probe.add_argument("--count", type=int, default=CALIB_MIN_PREWINDOW_SAMPLES)
    p_rep = sub.add_parser("report")
    p_rep.add_argument("--run-dir", required=True)
    args = parser.parse_args(argv)

    if args.cmd == "identity":
        cmd_identity(DEFAULT_BENCH_ROOT / "product-identity.json")
        return 0
    if args.cmd == "probe":
        probe = run_prewindow_probe(bench_root=Path(args.bench_root),
                                    canonical=Path(args.canonical), count=args.count)
        print(json.dumps({k: probe[k] for k in
                          ("path", "rows", "cpu_samples", "in_band", "cell")},
                         indent=2, sort_keys=True))
        # a probe that is already out of band cannot admit a window; say so here too
        admission = prewindow_admission(probe)
        return 0 if admission["admitted"] else admission["exit_code"]
    if args.cmd == "fanout":
        root = Path(args.inputs_root) if args.inputs_root else DEFAULT_BENCH_ROOT / "inputs"
        report = cmd_fanout(DEFAULT_CANONICAL, root, DEFAULT_BENCH_ROOT / "fan-out-report.json")
        print(json.dumps({"mismatches": report["mismatches"],
                          "checked_files": report["checked_files"]}, indent=2))
        return 0 if report["mismatches"] == 0 else 1
    if args.cmd == "run":
        reps = tuple(int(x) for x in args.reps.split(","))
        manifest = cmd_run(Path(args.bench_root), args.run_id, Path(args.canonical),
                           Path(args.manifest), reps=reps,
                           probe_path=Path(args.prewindow_probe)
                           if args.prewindow_probe else None)
        # exit 3 = the window ran but cannot certify P5/P6/P7 (doc §4.2(3))
        return 0 if (manifest.get("window_state") or {}).get("certifiable") else 3
    if args.cmd == "report":
        scored = cmd_report(Path(args.run_dir))
        print(json.dumps(scored["verdicts"], indent=2, sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
