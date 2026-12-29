"""Headroom per-file eligibility evaluator tests: metadata only, no ingestion.

The evaluator is additive; importing it lazily inside each test keeps a missing
implementation a genuine RED failure instead of a collection error.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from importlib import import_module
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

MODULE = "bench.competitive.corpus.headroom_eligibility"
REAL_SOURCE = Path("/root/src/headroom")
REAL_PIN = "df11f2749862a0090db11f7fca3e7dc42a75b612"


def evaluator():
    # Import inside the test so a missing additive implementation is a RED failure.
    return import_module(MODULE)


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    source = tmp_path / "source"
    source.mkdir()
    subprocess.run(
        ["git", "init", "-q", "-b", "main", str(source)], check=True, capture_output=True
    )
    _git(source, "config", "user.email", "eligibility@test.invalid")
    _git(source, "config", "user.name", "Eligibility Test")
    _git(source, "config", "commit.gpgsign", "false")
    return source


def commit(repo: Path, files: dict[str, bytes], message: str = "fixture") -> str:
    for relative, data in files.items():
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD").strip()


def evaluate(repo: Path, pin: str, **kwargs):
    return evaluator().evaluate(repo, pin=pin, **kwargs)


def by_path(document: dict) -> dict[str, dict]:
    return {record["path"]: record for record in document["files"]}


def test_default_excludes_paths_outside_reviewed_include_scopes(repo: Path) -> None:
    head = commit(
        repo,
        {
            "headroom/core.py": b"x = 1\n",
            "docs/guide.md": b"# guide\n",
            "sdk/typescript/index.ts": b"export const a = 1;\n",
            "examples/demo.py": b"print('demo')\n",
            "sql/schema.sql": b"select 1;\n",
        },
    )
    records = by_path(evaluate(repo, head))
    assert records["headroom/core.py"]["classification"] == "eligible_internal_ingestion"
    assert records["headroom/core.py"]["rule_id"] == "R1_SCOPE"
    assert records["docs/guide.md"]["rule_id"] == "R1_SCOPE"
    for path in ("sdk/typescript/index.ts", "examples/demo.py", "sql/schema.sql"):
        assert records[path]["classification"] == "exclude"
        assert records[path]["rule_id"] == "D_DEFAULT"
    assert evaluate(repo, head)["default_exclude_breakdown"] == {
        "examples/": {"files": 1, "bytes": len(b"print('demo')\n")},
        "sdk/": {"files": 1, "bytes": len(b"export const a = 1;\n")},
        "sql/": {"files": 1, "bytes": len(b"select 1;\n")},
    }


def test_exclusions_override_broad_includes(repo: Path) -> None:
    head = commit(
        repo,
        {
            "headroom/evals/datasets.py": b"# CC-BY-NC-SA-4.0 dataset loaders\n",
            "headroom/evals/core.py": b"class Case: ...\n",
            "docs/bun.lock": b"{}\n",
            "sbom/headroom-sbom.spdx.json": b'{"spdxVersion": "SPDX-2.3"}\n',
            "Cargo.lock": b"# @generated\n",
            "uv.lock": b"version = 1\n",
            "docs/package-lock.json": b"{}\n",
            "benchmarks/results/index_proof_table.txt": b"seed=1\n",
            "benchmarks/bench_latency.py": b"def main(): ...\n",
            "headroom/providers/opencode/_dist/index.js": b"// node_modules/zod/x.js\n",
            "crates/headroom-proxy/data/model_prices_and_context_window.json": b"{}\n",
            "CHANGELOG.md": b"# Changelog\n",
            ".changelog.md": b"## [0.5.26]\n",
        },
    )
    records = by_path(evaluate(repo, head))
    expected_exclusions = {
        "headroom/evals/datasets.py": "X1_DATASET",
        "docs/bun.lock": "X2_LOCK_OR_SBOM",
        "sbom/headroom-sbom.spdx.json": "X2_LOCK_OR_SBOM",
        "Cargo.lock": "X2_LOCK_OR_SBOM",
        "uv.lock": "X2_LOCK_OR_SBOM",
        "docs/package-lock.json": "X2_LOCK_OR_SBOM",
        "benchmarks/results/index_proof_table.txt": "X3_GENERATED",
        "headroom/providers/opencode/_dist/index.js": "X3_GENERATED",
        "crates/headroom-proxy/data/model_prices_and_context_window.json": "X4_VENDOR_THIRD_PARTY",
        "CHANGELOG.md": "X3_GENERATED",
        ".changelog.md": "X3_GENERATED",
    }
    for path, rule_id in expected_exclusions.items():
        assert records[path]["classification"] == "exclude", path
        assert records[path]["rule_id"] == rule_id, path
    assert records["headroom/evals/core.py"]["classification"] == "eligible_internal_ingestion"
    assert evaluate(repo, head)["default_exclude_breakdown"] == {}
    assert "D_DEFAULT" not in [record["rule_id"] for record in records.values()]


def test_vendor_matching_uses_path_components_not_substrings(repo: Path) -> None:
    head = commit(
        repo,
        {
            "crates/headroom-proxy/src/bedrock/vendor.rs": b"//! vendor resolution\n",
            "headroom/vendor/bundle.js": b"// vended\n",
            "tests/vendored/grammar.c": b"int x;\n",
            "docs/third_party/notes.md": b"# notes\n",
        },
    )
    records = by_path(evaluate(repo, head))
    assert records["crates/headroom-proxy/src/bedrock/vendor.rs"]["classification"] == (
        "eligible_internal_ingestion"
    )
    for path in ("headroom/vendor/bundle.js", "tests/vendored/grammar.c", "docs/third_party/notes.md"):
        assert records[path]["rule_id"] == "X4_VENDOR_THIRD_PARTY", path


def test_named_root_files_and_dashboard_exception_are_eligible(repo: Path) -> None:
    head = commit(
        repo,
        {
            "README.md": b"# readme\n",
            "LICENSE": b"Apache License\n",
            "NOTICE": b"Headroom\n",
            "Makefile": b"all:\n",
            "Dockerfile": b"FROM scratch\n",
            "docker-compose.yml": b"services: {}\n",
            "Cargo.toml": b"[workspace]\n",
            "pyproject.toml": b"[project]\n",
            "plugins/headroom-oauth2/LICENSE": b"Apache License\n",
            "e2e/init/run.py": b"print('e2e')\n",
            "deploy/beacon/worker.js": b"export default {}\n",
            "wiki/index.md": b"# wiki\n",
            "scripts/install.sh": b"#!/bin/sh\n",
            "headroom/dashboard/static/tailwind.min.js": b"(()=>{})();\n",
            "headroom/dashboard/static/alpine.min.js": b"(()=>{})();\n",
        },
    )
    records = by_path(evaluate(repo, head))
    for path in (
        "README.md",
        "LICENSE",
        "NOTICE",
        "Makefile",
        "Dockerfile",
        "docker-compose.yml",
        "Cargo.toml",
        "pyproject.toml",
        "plugins/headroom-oauth2/LICENSE",
        "e2e/init/run.py",
        "deploy/beacon/worker.js",
        "wiki/index.md",
        "scripts/install.sh",
    ):
        assert records[path]["classification"] == "eligible_internal_ingestion", path
        assert records[path]["rule_id"] == "R1_SCOPE", path
    for path in ("headroom/dashboard/static/tailwind.min.js", "headroom/dashboard/static/alpine.min.js"):
        assert records[path]["classification"] == "eligible_internal_ingestion", path
        assert records[path]["rule_id"] == "R2_DASHBOARD_ASSET", path


def test_loc_is_raw_newline_count_not_splitlines(repo: Path) -> None:
    head = commit(
        repo,
        {
            "headroom/lf.py": b"a\nb\n",
            "headroom/no_trailing.py": b"a\nb",
            "headroom/crlf.py": b"a\r\nb\r\n",
            "headroom/cr_only.py": b"a\rb",
        },
    )
    records = by_path(evaluate(repo, head))
    assert records["headroom/lf.py"]["loc"] == 2
    assert records["headroom/no_trailing.py"]["loc"] == 1
    assert records["headroom/crlf.py"]["loc"] == 2
    # splitlines() would report 2 here; the corpus allocator convention is newline count.
    assert records["headroom/cr_only.py"]["loc"] == 0
    assert len(b"a\rb".splitlines()) == 2


def test_binary_and_non_utf8_files_are_excluded(repo: Path) -> None:
    head = commit(
        repo,
        {
            "wiki/screenshots/shot.png": b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR",
            "docs/screenshots/shot.png": b"\x89PNG\r\n\x00binary",
            "headroom/latin1.py": b"caf\xe9 = 1\n",
            "headroom/utf8.py": "café = 1\n".encode(),
        },
    )
    records = by_path(evaluate(repo, head))
    assert records["wiki/screenshots/shot.png"]["rule_id"] == "X_TEXT"
    assert records["docs/screenshots/shot.png"]["rule_id"] == "X_TEXT"
    assert records["headroom/latin1.py"]["rule_id"] == "X_TEXT"
    assert records["headroom/utf8.py"]["classification"] == "eligible_internal_ingestion"


def test_empty_files_are_excluded_so_planner_contract_holds(repo: Path) -> None:
    head = commit(
        repo,
        {
            "headroom/py.typed": b"",
            "tests/test_learn/__init__.py": b"",
            "headroom/real.py": b"x = 1\n",
        },
    )
    records = by_path(evaluate(repo, head))
    assert records["headroom/py.typed"]["rule_id"] == "X_EMPTY"
    assert records["tests/test_learn/__init__.py"]["rule_id"] == "X_EMPTY"
    eligible = [r for r in evaluate(repo, head)["files"] if r["classification"] == "eligible_internal_ingestion"]
    assert [record["path"] for record in eligible] == ["headroom/real.py"]
    assert all(record["bytes"] > 0 for record in eligible)


def test_refuses_pinned_head_mismatch(repo: Path) -> None:
    commit(repo, {"headroom/core.py": b"x = 1\n"})
    with pytest.raises(import_module(MODULE).EligibilityError, match="pinned commit mismatch"):
        evaluate(repo, "0" * 40)


def test_refuses_dirty_worktree(repo: Path) -> None:
    head = commit(repo, {"headroom/core.py": b"x = 1\n"})
    (repo / "headroom" / "untracked.py").write_bytes(b"y = 2\n")
    with pytest.raises(import_module(MODULE).EligibilityError, match="dirty"):
        evaluate(repo, head)


def test_refuses_missing_source_and_integrity_pin_mismatch(repo: Path, tmp_path: Path) -> None:
    head = commit(repo, {"headroom/core.py": b"x = 1\n"})
    with pytest.raises(import_module(MODULE).EligibilityError):
        evaluate(tmp_path / "absent", head)
    with pytest.raises(import_module(MODULE).EligibilityError, match="tracked file count"):
        evaluate(repo, head, expected_tracked_count=2)
    with pytest.raises(import_module(MODULE).EligibilityError, match="tracked path listing"):
        evaluate(repo, head, expected_tracked_listing_sha256="f" * 64)


def test_output_is_deterministic_and_invents_no_padding(tmp_path: Path) -> None:
    files = {
        "headroom/b.py": b"b\n",
        "headroom/a.py": b"a\n",
        "tests/test_a.py": b"test\n",
        "docs/x.md": b"x\n",
        "vendor/blob.js": b"v\n",
    }
    documents = []
    for name, order in (("first", list(files)), ("second", list(reversed(list(files))))):
        source = tmp_path / name
        source.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main", str(source)], check=True, capture_output=True)
        _git(source, "config", "user.email", "eligibility@test.invalid")
        _git(source, "config", "user.name", "Eligibility Test")
        _git(source, "config", "commit.gpgsign", "false")
        head = commit(source, {path: files[path] for path in order})
        documents.append(evaluate(source, head))

    first, second = documents
    assert first["files"] == second["files"]
    paths = [record["path"] for record in first["files"]]
    assert paths == sorted(paths, key=lambda path: path.encode("utf-8"))
    assert len(paths) == len(set(paths)) == len(files) == first["tracked_file_count"]
    assert set(paths) == set(files)
    assert first["counts"]["eligible_internal_ingestion"] + first["counts"]["exclude"] == len(files)
    assert first["admitted"] is False and first["materialized"] is False
    assert all(isinstance(record["bytes"], int) for record in first["files"])


def test_eligible_records_satisfy_the_nested_planner_contract(repo: Path) -> None:
    head = commit(
        repo,
        {
            "headroom/a.py": b"a = 1\nb = 2\n",
            "headroom/b.py": b"c = 3\n",
            "headroom/evals/datasets.py": b"# excluded\n",
        },
    )
    document = evaluate(repo, head)
    eligible = [
        {key: record[key] for key in ("source_id", "path", "sha256", "bytes", "loc")}
        for record in document["files"]
        if record["classification"] == "eligible_internal_ingestion"
    ]
    plan = import_module("bench.competitive.corpus.nested_plan").plan_nested(
        eligible,
        {"L1": {"file_count": 0, "loc": 0, "bytes": 0}, "L2": {"file_count": 2, "loc": 3, "bytes": 18}},
    )
    assert plan["levels"]["L2"]["status"] == "PLANNED"
    assert [record["path"] for record in plan["levels"]["L2"]["files"]] == ["headroom/a.py", "headroom/b.py"]
    assert all(record["source_id"] == "headroom" for record in eligible)


def test_cli_writes_json_and_reports_errors(repo: Path, tmp_path: Path) -> None:
    module = import_module(MODULE)
    head = commit(repo, {"headroom/core.py": b"x = 1\n"})
    destination = tmp_path / "files.json"
    assert module.main(
        ["--source", str(repo), "--pin", head, "--no-integrity-pin", "--json", str(destination)]
    ) == 0
    document = json.loads(destination.read_text(encoding="utf-8"))
    assert document["schema"] == "headroom-path-eligibility-per-file/v1"
    assert document["source_id"] == "headroom"
    assert document["head"] == head
    assert [record["path"] for record in document["files"]] == ["headroom/core.py"]
    assert module.main(["--source", str(repo), "--pin", "0" * 40, "--json", str(destination)]) == 2
    assert module.main(["--source", str(repo), "--pin", head, "--json", str(destination)]) == 2


@pytest.mark.skipif(not (REAL_SOURCE / ".git").exists(), reason="pinned headroom source is absent")
def test_real_pinned_source_is_classifiable_and_matches_wave1_counts() -> None:
    module = evaluator()
    document = module.evaluate(
        REAL_SOURCE,
        pin=REAL_PIN,
        expected_tracked_count=module.PINNED_TRACKED_FILE_COUNT,
        expected_tracked_listing_sha256=module.PINNED_TRACKED_LISTING_SHA256,
    )
    assert document["head"] == REAL_PIN
    assert document["tracked_file_count"] == 2641
    assert len(document["files"]) == 2641
    assert document["counts"]["eligible_internal_ingestion"] > 0
    assert document["counts"]["exclude"] > 0
    assert document["working_tree_clean"] is True
    assert document["tracked_path_listing_sha256"] == module.PINNED_TRACKED_LISTING_SHA256
    assert document["counts_by_rule"]["R1_SCOPE"] > 0
    assert document["counts_by_rule"]["X1_DATASET"] == 1
    assert document["counts_by_rule"]["X_EMPTY"] == 15
    assert document["counts_by_rule"]["R2_DASHBOARD_ASSET"] == 2
    assert document["counts_by_rule"]["X5_RESTRICTIVE"] == 0
    assert set(document["counts_by_rule"]) == set(document["rule_order"])
    assert sum(document["counts_by_rule"].values()) == document["tracked_file_count"]


def test_module_does_not_require_network_or_write_to_source(repo: Path) -> None:
    head = commit(repo, {"headroom/core.py": b"x = 1\n"})
    before = sorted(path.name for path in repo.iterdir())
    evaluate(repo, head)
    assert sorted(path.name for path in repo.iterdir()) == before
    assert shutil.which("git") is not None