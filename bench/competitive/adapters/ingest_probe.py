"""Ingest probe: prove each product can ingest a tiny real corpus and answer one query.

This is an engineering probe, not a benchmark.  It runs each product's real
CLI against a two-file corpus (one Python, one JavaScript) and records the
exact argv, exit code, wall-clock duration, and a small stdout/stderr window
for the ingest step and one deterministic query step.  No performance claims
are made; durations exist only to prove the command actually ran.

Classification per product:

* ``READY``       -- ingest exited 0 AND the query exited 0 AND the query
                     output contains the expected deterministic marker.
* ``ERROR``       -- the executable ran but ingest or query failed, or the
                     query succeeded without the expected marker.
* ``UNSUPPORTED`` -- the product declares no ingest/query capability, or the
                     executable cannot be resolved at all (nothing was run).

Executable resolution is explicit-only: pass an absolute path per product or
set ``KYC_BIN`` / ``GRAPHIFY_BIN`` / ``CODEGRAPH_BIN``.  PATH is never
searched, matching the no-fallback discipline of ``preflight/``.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCHEMA = "competitive.ingest_probe.v1"

#: Deterministic query marker: the Python file defines ``greet`` at line 4.
QUERY_TERM = "greet"
EXPECTED_MARKER = "greet"

HELLO_PY = '''"""Tiny real module for ingest probing."""


def greet(name: str) -> str:
    """Return a greeting for ``name``."""
    return f"hello, {name}"


def main() -> None:
    print(greet("world"))


if __name__ == "__main__":
    main()
'''

MATH_JS = """// Tiny real module for ingest probing.
function add(a, b) {
  return a + b;
}

function main() {
  console.log(add(2, 3));
}

main();
"""

_CORPUS_FILES = {"hello.py": HELLO_PY, "math.js": MATH_JS}

#: Environment scrubbed into every child so a measured run never phones home.
_SCRUBBED_ENV = {"CODEGRAPH_TELEMETRY": "0", "DO_NOT_TRACK": "1"}

_OUTPUT_WINDOW = 4000


class ProbeStatus:
    READY = "READY"
    UNSUPPORTED = "UNSUPPORTED"
    ERROR = "ERROR"


@dataclass(frozen=True)
class CommandRecord:
    """One real subprocess invocation: exact argv, exit code, timing, output window."""

    step: str
    argv: tuple[str, ...]
    exit_code: int | None
    duration_ms: int
    stdout_tail: str
    stderr_tail: str
    timed_out: bool = False

    def to_json(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "argv": list(self.argv),
            "exit_code": self.exit_code,
            "duration_ms": self.duration_ms,
            "stdout_tail": self.stdout_tail,
            "stderr_tail": self.stderr_tail,
            "timed_out": self.timed_out,
        }


@dataclass(frozen=True)
class ProductProbe:
    product: str
    status: str
    executable: str | None
    commands: tuple[CommandRecord, ...] = ()
    reason: str = ""
    marker_found: bool = False

    def to_json(self) -> dict[str, Any]:
        return {
            "product": self.product,
            "status": self.status,
            "executable": self.executable,
            "reason": self.reason,
            "marker_found": self.marker_found,
            "commands": [c.to_json() for c in self.commands],
        }


@dataclass(frozen=True)
class ProductSpec:
    """How to drive one product's ingest -> query path on a corpus copy.

    ``ingest_argv``/``query_argv`` are callables so paths land verbatim in the
    recorded argv.  ``corpus_subdir`` isolates products whose state is written
    inside the target (CodeGraph always; Graphify unless ``--out``).
    """

    product: str
    env_var: str
    default_executable: str | None
    ingest_argv: Any
    query_argv: Any
    query_expects_marker: bool = True
    extra_env: Mapping[str, str] = field(default_factory=dict)


def _resolve_executable(spec: ProductSpec, environ: Mapping[str, str]) -> tuple[Path | None, str]:
    """Explicit-only resolution: env override, then the spec default. Never PATH."""
    override = environ.get(spec.env_var)
    candidates: list[tuple[str, Path]] = []
    if override:
        candidates.append((f"env:{spec.env_var}", Path(override).expanduser()))
    if spec.default_executable:
        candidates.append(("default", Path(spec.default_executable).expanduser()))
    for source, path in candidates:
        if path.is_file() and os.access(path, os.X_OK):
            return path.resolve(), ""
        if override and source.startswith("env:"):
            return None, f"explicit {spec.env_var} override {path} is not an executable file"
    return None, f"no executable resolved for {spec.product} (set {spec.env_var})"


def _tail(text: str) -> str:
    return text[-_OUTPUT_WINDOW:] if len(text) > _OUTPUT_WINDOW else text


def _run(step: str, argv: Sequence[str], *, env: Mapping[str, str], timeout: float) -> CommandRecord:
    started = time.monotonic()
    try:
        completed = subprocess.run(
            list(argv),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=dict(env),
        )
    except subprocess.TimeoutExpired as exc:
        duration_ms = int((time.monotonic() - started) * 1000)
        stdout = exc.stdout.decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode(errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return CommandRecord(step, tuple(argv), None, duration_ms, _tail(stdout), _tail(stderr or "timeout"), True)
    except OSError as exc:
        duration_ms = int((time.monotonic() - started) * 1000)
        return CommandRecord(step, tuple(argv), None, duration_ms, "", f"{type(exc).__name__}: {exc}")
    duration_ms = int((time.monotonic() - started) * 1000)
    return CommandRecord(
        step, tuple(argv), completed.returncode, duration_ms, _tail(completed.stdout), _tail(completed.stderr)
    )


def write_corpus(root: Path) -> Path:
    """Materialize the two-file probe corpus under ``root`` and return its path."""
    corpus = root / "corpus"
    corpus.mkdir(parents=True, exist_ok=True)
    for name, content in _CORPUS_FILES.items():
        (corpus / name).write_text(content)
    return corpus


def _marker_present(record: CommandRecord) -> bool:
    return EXPECTED_MARKER in record.stdout_tail or EXPECTED_MARKER in record.stderr_tail


def probe_product(spec: ProductSpec, workdir: Path, *, environ: Mapping[str, str] | None = None,
                  timeout: float = 300.0) -> ProductProbe:
    """Run one product's ingest -> query path against a fresh corpus copy.

    Each product gets its own corpus copy under ``workdir/<product>/`` so
    products that write state into the target (CodeGraph's ``.codegraph/``)
    cannot contaminate another product's input bytes.
    """
    env = dict(os.environ if environ is None else environ)
    env.update(_SCRUBBED_ENV)
    env.update(spec.extra_env)

    executable, fault = _resolve_executable(spec, env)
    if executable is None:
        return ProductProbe(spec.product, ProbeStatus.UNSUPPORTED, None, (), fault)

    product_dir = workdir / spec.product
    product_dir.mkdir(parents=True, exist_ok=True)
    corpus = write_corpus(product_dir)

    commands: list[CommandRecord] = []
    ingest = _run("ingest", spec.ingest_argv(executable, corpus, product_dir), env=env, timeout=timeout)
    commands.append(ingest)
    if ingest.exit_code != 0:
        return ProductProbe(
            spec.product, ProbeStatus.ERROR, str(executable), tuple(commands),
            f"ingest failed (exit_code={ingest.exit_code}, timed_out={ingest.timed_out})",
        )

    query = _run("query", spec.query_argv(executable, corpus, product_dir), env=env, timeout=timeout)
    commands.append(query)
    if query.exit_code != 0:
        return ProductProbe(
            spec.product, ProbeStatus.ERROR, str(executable), tuple(commands),
            f"query failed (exit_code={query.exit_code}, timed_out={query.timed_out})",
        )

    marker_found = _marker_present(query)
    if spec.query_expects_marker and not marker_found:
        return ProductProbe(
            spec.product, ProbeStatus.ERROR, str(executable), tuple(commands),
            f"query exited 0 but output lacks the deterministic marker {EXPECTED_MARKER!r}",
        )
    return ProductProbe(spec.product, ProbeStatus.READY, str(executable), tuple(commands), marker_found=marker_found)


def _kyc_ingest(exe: Path, corpus: Path, product_dir: Path) -> tuple[str, ...]:
    state = product_dir / "state"
    state.mkdir(exist_ok=True)
    return (
        str(exe),
        "--store", str(state / "kyc.sqlite3"),
        "--output-root", str(state / "projection"),
        "ingest", str(corpus), "--apply", "--json",
    )


def _kyc_query(exe: Path, corpus: Path, product_dir: Path) -> tuple[str, ...]:
    # Symbol-level query with a deterministic answer on the probe corpus:
    # main (hello.py:L9) calls greet (hello.py:L4).  The free-text ``query``
    # verb answers with hashed node ids and empty results on a corpus this
    # small, so it cannot evidence the marker; ``codeintel callees-of`` can.
    state = product_dir / "state"
    return (
        str(exe),
        "--store", str(state / "kyc.sqlite3"),
        "--output-root", str(state / "projection"),
        "codeintel", "callees-of", "main", "--file", "hello.py",
    )


def _graphify_ingest(exe: Path, corpus: Path, product_dir: Path) -> tuple[str, ...]:
    return (str(exe), "extract", str(corpus), "--code-only", "--out", str(product_dir / "state"))


def _graphify_query(exe: Path, corpus: Path, product_dir: Path) -> tuple[str, ...]:
    graph = product_dir / "state" / "graphify-out" / "graph.json"
    return (str(exe), "query", f"where is the {QUERY_TERM} function", "--graph", str(graph))


def _codegraph_ingest(exe: Path, corpus: Path, product_dir: Path) -> tuple[str, ...]:
    return (str(exe), "init", str(corpus), "-y")


def _codegraph_query(exe: Path, corpus: Path, product_dir: Path) -> tuple[str, ...]:
    return (str(exe), "query", QUERY_TERM, "-p", str(corpus), "--json")


DEFAULT_SPECS: tuple[ProductSpec, ...] = (
    ProductSpec(
        product="kyc",
        env_var="KYC_BIN",
        default_executable="/root/know-your-context/.venv/bin/know-your-context",
        ingest_argv=_kyc_ingest,
        query_argv=_kyc_query,
    ),
    ProductSpec(
        product="graphify",
        env_var="GRAPHIFY_BIN",
        default_executable="/usr/local/bin/graphify",
        ingest_argv=_graphify_ingest,
        query_argv=_graphify_query,
    ),
    ProductSpec(
        product="codegraph",
        env_var="CODEGRAPH_BIN",
        default_executable="/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph",
        ingest_argv=_codegraph_ingest,
        query_argv=_codegraph_query,
    ),
)


def probe_all(workdir: Path | None = None, *, specs: Sequence[ProductSpec] = DEFAULT_SPECS,
              environ: Mapping[str, str] | None = None, timeout: float = 300.0) -> dict[str, Any]:
    """Probe every product and return a JSON-compatible evidence record."""
    owned_tmp: tempfile.TemporaryDirectory[str] | None = None
    if workdir is None:
        owned_tmp = tempfile.TemporaryDirectory(prefix="ingest-probe-")
        workdir = Path(owned_tmp.name)
    try:
        results = [probe_product(spec, workdir, environ=environ, timeout=timeout) for spec in specs]
        return {
            "schema": SCHEMA,
            "corpus_files": sorted(_CORPUS_FILES),
            "query_term": QUERY_TERM,
            "expected_marker": EXPECTED_MARKER,
            "results": [r.to_json() for r in results],
        }
    finally:
        if owned_tmp is not None:
            owned_tmp.cleanup()


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--workdir", type=Path, default=None,
                        help="Keep probe artifacts here instead of a deleted temp dir.")
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args(argv)
    report = probe_all(args.workdir, timeout=args.timeout)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if all(r["status"] == ProbeStatus.READY for r in report["results"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
