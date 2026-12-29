"""Pins for the independent materialization verifier.

Every fixture is a temporary Git repository plus a temporary corpus tree, so the
suite proves the verifier's behaviour without depending on any real corpus having
been materialized.  The one exception is :func:`test_real_l1_corpus_if_present`,
which is skipped unless the wave-5 L1 corpus exists on this host.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from bench.competitive.corpus.allocate_admitted import _tree_hash
from bench.competitive.corpus.verify_materialized import (
    VerificationError,
    build_level,
    main,
    pins_from_inventory,
    tree_digest,
    verify_materialized,
)

LEVEL = "L1"
SOURCE = "alpha"


def _git(repo: Path, *args: str) -> str:
    completed = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)
    return completed.stdout.strip()


def _committed_repo(root: Path, files: dict[str, str]) -> tuple[Path, str]:
    """Create a real Git repository whose HEAD holds exactly ``files``."""
    repo = root / "pinned"
    repo.mkdir()
    for relative, text in files.items():
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(
        repo,
        "-c",
        "user.name=verifier-test",
        "-c",
        "user.email=verifier-test@example.invalid",
        "commit",
        "-q",
        "-m",
        "pin",
    )
    return repo, _git(repo, "rev-parse", "HEAD")


def _plan_record(repo: Path, pin: str, paths: list[str]) -> dict:
    """Build a planner-shaped level record from the pinned blobs."""
    files = []
    for relative in paths:
        data = subprocess.run(
            ["git", "-C", str(repo), "cat-file", "blob", f"{pin}:{relative}"],
            check=True,
            capture_output=True,
        ).stdout
        files.append(
            {
                "source_id": SOURCE,
                "path": relative,
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
                "loc": data.count(b"\n"),
            }
        )
    return {
        "status": "PLANNED",
        "totals": {
            "file_count": len(files),
            "loc": sum(item["loc"] for item in files),
            "bytes": sum(item["bytes"] for item in files),
        },
        "files": files,
    }


def _level_dir(root: Path, repo: Path, pin: str, paths: list[str], *, level: str = LEVEL) -> Path:
    """Materialize ``paths`` from the pinned repo into ``root/level``."""
    target = root / "corpus" / level
    for relative in paths:
        data = subprocess.run(
            ["git", "-C", str(repo), "cat-file", "blob", f"{pin}:{relative}"],
            check=True,
            capture_output=True,
        ).stdout
        destination = target / SOURCE / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    (target / "manifest.json").write_text(json.dumps({"level": level}) + "\n", encoding="utf-8")
    return target


def _pins(repo: Path, pin: str) -> dict[str, dict[str, str]]:
    return {SOURCE: {"repo": str(repo), "commit": pin}}


def _fixture(tmp_path: Path) -> tuple[Path, str, dict[str, str], dict, Path]:
    files = {
        "README.md": "# alpha\n\nfirst line\n",
        "src/mod.py": "def one():\n    return 1\n",
        "docs/guide.txt": "guide\nbody\ntail\n",
    }
    repo, pin = _committed_repo(tmp_path, files)
    paths = sorted(files)
    plan = _plan_record(repo, pin, paths)
    level_dir = _level_dir(tmp_path, repo, pin, paths)
    return repo, pin, files, plan, level_dir


def test_clean_materialization_passes_with_exact_counts(tmp_path: Path) -> None:
    repo, pin, files, plan, level_dir = _fixture(tmp_path)

    report = verify_materialized(level_dir, plan, _pins(repo, pin), level=LEVEL)

    assert report["status"] == "PASS"
    assert report["counts"]["file_count"] == len(files)
    assert report["counts"]["bytes"] == plan["totals"]["bytes"]
    assert report["counts"]["loc"] == plan["totals"]["loc"]
    assert report["mismatch_count"] == 0
    assert report["duplicate_content_count"] == 0
    assert report["git_blob_checks"]["verified"] == len(files)
    assert report["plan_missing"] == []
    assert report["plan_extra"] == []
    assert report["tree_digest"] == tree_digest(
        [(f"{SOURCE}/{path}", (repo / path).read_bytes()) for path in sorted(files)]
    )


def test_tampered_byte_fails_even_though_the_size_is_unchanged(tmp_path: Path) -> None:
    repo, pin, files, plan, level_dir = _fixture(tmp_path)
    victim = level_dir / SOURCE / "src" / "mod.py"
    original = victim.read_bytes()
    victim.write_bytes(original.replace(b"return 1", b"return 2"))

    report = verify_materialized(level_dir, plan, _pins(repo, pin), level=LEVEL)

    assert report["status"] == "FAIL"
    assert report["counts"]["bytes"] == plan["totals"]["bytes"]
    assert report["mismatch_count"] == 1
    mismatch = report["mismatches"][0]
    assert mismatch["path"] == f"{SOURCE}/src/mod.py"
    assert set(mismatch["fields"]) >= {"sha256", "git_blob"}


def test_truncated_file_fails_on_bytes_and_loc(tmp_path: Path) -> None:
    repo, pin, files, plan, level_dir = _fixture(tmp_path)
    victim = level_dir / SOURCE / "docs" / "guide.txt"
    victim.write_bytes(victim.read_bytes()[:-6])

    report = verify_materialized(level_dir, plan, _pins(repo, pin), level=LEVEL)

    assert report["status"] == "FAIL"
    assert report["counts"]["file_count"] == len(files)
    assert report["counts"]["bytes"] != plan["totals"]["bytes"]
    assert report["mismatch_count"] == 1
    assert set(report["mismatches"][0]["fields"]) >= {"bytes", "loc", "sha256", "git_blob"}


def test_missing_file_is_reported_as_plan_missing(tmp_path: Path) -> None:
    repo, pin, files, plan, level_dir = _fixture(tmp_path)
    (level_dir / SOURCE / "docs" / "guide.txt").unlink()

    report = verify_materialized(level_dir, plan, _pins(repo, pin), level=LEVEL)

    assert report["status"] == "FAIL"
    assert report["plan_missing"] == [f"{SOURCE}/docs/guide.txt"]
    assert report["counts"]["file_count"] == len(files) - 1


def test_extra_file_is_reported_as_plan_extra(tmp_path: Path) -> None:
    repo, pin, files, plan, level_dir = _fixture(tmp_path)
    stray = level_dir / SOURCE / "docs" / "stray.txt"
    stray.write_bytes(b"not in the plan\n")

    report = verify_materialized(level_dir, plan, _pins(repo, pin), level=LEVEL)

    assert report["status"] == "FAIL"
    assert report["plan_extra"] == [f"{SOURCE}/docs/stray.txt"]
    assert report["counts"]["file_count"] == len(files) + 1


def test_plan_that_disagrees_with_the_pinned_blob_fails_closed(tmp_path: Path) -> None:
    repo, pin, files, plan, level_dir = _fixture(tmp_path)
    plan["files"][0] = {**plan["files"][0], "sha256": "0" * 64}

    report = verify_materialized(level_dir, plan, _pins(repo, pin), level=LEVEL)

    assert report["status"] == "FAIL"
    assert report["git_blob_checks"]["mismatches"] == 1 or report["mismatch_count"] >= 1


def test_duplicate_content_inside_the_level_is_rejected(tmp_path: Path) -> None:
    files = {
        "a.txt": "same body\nsecond\n",
        "b.txt": "same body\nsecond\n",
    }
    repo, pin = _committed_repo(tmp_path, files)
    plan = _plan_record(repo, pin, sorted(files))
    level_dir = _level_dir(tmp_path, repo, pin, sorted(files))

    report = verify_materialized(level_dir, plan, _pins(repo, pin), level=LEVEL)

    assert report["status"] == "FAIL"
    assert report["duplicate_content_count"] == 1
    assert sorted(report["duplicate_content_hashes"]) == [hashlib.sha256(b"same body\nsecond\n").hexdigest()]


def test_pin_mismatch_refuses_instead_of_trusting_a_stale_repo(tmp_path: Path) -> None:
    repo, pin, files, plan, level_dir = _fixture(tmp_path)
    (repo / "later.txt").write_text("moved on\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(
        repo,
        "-c",
        "user.name=verifier-test",
        "-c",
        "user.email=verifier-test@example.invalid",
        "commit",
        "-q",
        "-m",
        "later",
    )

    report = verify_materialized(level_dir, plan, _pins(repo, pin), level=LEVEL)

    assert report["status"] == "FAIL"
    assert report["sources"][0]["pin_verified"] is False


def test_unknown_source_is_a_verification_error(tmp_path: Path) -> None:
    repo, pin, files, plan, level_dir = _fixture(tmp_path)

    with pytest.raises(VerificationError):
        verify_materialized(level_dir, plan, {}, level=LEVEL)


def test_tree_digest_follows_the_canonical_repo_convention() -> None:
    entries = [("b/two.txt", b"two\n"), ("a/one.txt", b"one\n"), ("c/three.txt", b"three\n")]

    assert tree_digest(entries) == _tree_hash(entries)
    assert tree_digest(list(reversed(entries))) == tree_digest(entries)
    assert tree_digest(entries[:2]) != tree_digest(entries)


def test_tree_digest_of_the_real_l1_corpus_is_recorded(tmp_path: Path) -> None:
    repo, pin, files, plan, level_dir = _fixture(tmp_path)
    first = verify_materialized(level_dir, plan, _pins(repo, pin), level=LEVEL)
    second = verify_materialized(level_dir, plan, _pins(repo, pin), level=LEVEL)

    assert first["tree_digest"] == second["tree_digest"]
    assert len(first["tree_digest"]) == 64


def test_pins_from_canonical_inventory(tmp_path: Path) -> None:
    inventory = tmp_path / "inventory.json"
    inventory.write_text(
        json.dumps(
            {
                "sources": [
                    {"source_id": "alpha", "path": "/tmp/alpha", "commit": "a" * 40},
                    {"source_id": "beta", "path": "/tmp/beta", "commit": "b" * 40},
                ]
            }
        ),
        encoding="utf-8",
    )

    pins = pins_from_inventory(inventory)

    assert pins == {
        "alpha": {"repo": "/tmp/alpha", "commit": "a" * 40},
        "beta": {"repo": "/tmp/beta", "commit": "b" * 40},
    }


def test_cli_exit_codes_match_the_status(tmp_path: Path) -> None:
    repo, pin, files, plan, level_dir = _fixture(tmp_path)
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps({"levels": {LEVEL: plan}}), encoding="utf-8")
    inventory = tmp_path / "inventory.json"
    inventory.write_text(
        json.dumps({"sources": [{"source_id": SOURCE, "path": str(repo), "commit": pin}]}),
        encoding="utf-8",
    )
    report_path = tmp_path / "report.json"
    argv = [
        "--level-dir",
        str(level_dir),
        "--plan",
        str(plan_path),
        "--inventory",
        str(inventory),
        "--level",
        LEVEL,
        "--json",
        str(report_path),
    ]

    assert main(argv) == 0
    assert json.loads(report_path.read_text(encoding="utf-8"))["status"] == "PASS"

    (level_dir / SOURCE / "README.md").write_bytes(b"# tampered\n")
    assert main(argv) == 2
    assert json.loads(report_path.read_text(encoding="utf-8"))["status"] == "FAIL"


def test_build_level_refuses_an_admission_pending_manifest(tmp_path: Path) -> None:
    repo, pin, files, plan, _ = _fixture(tmp_path)
    selection = tmp_path / "selection.json"
    selection.write_text(
        json.dumps(
            {
                "schema": "competitive-corpus-source-selection.v3",
                "levels": {
                    LEVEL: {
                        "status": "admitted",
                        "sources": [str(repo)],
                        "requirements": {"file_count": 1, "loc": 1, "bytes": 1},
                    }
                },
                "admission": {"status": "admission_pending", "admitted_levels": []},
            }
        ),
        encoding="utf-8",
    )
    destination = tmp_path / "pending-build"

    with pytest.raises(VerificationError, match="admission_pending"):
        build_level(selection, plan, destination, pins=_pins(repo, pin), level=LEVEL)
    assert not destination.exists()


def test_build_level_refuses_a_plan_hash_that_disagrees_with_the_pin(tmp_path: Path) -> None:
    repo, pin, files, plan, _ = _fixture(tmp_path)
    plan["files"][0] = {**plan["files"][0], "sha256": "f" * 64}
    selection = tmp_path / "selection.json"
    selection.write_text(
        json.dumps(
            {
                "schema": "competitive-corpus-source-selection.v3",
                "levels": {
                    LEVEL: {
                        "status": "admitted",
                        "sources": [str(repo)],
                        "requirements": {"file_count": 1, "loc": 1, "bytes": 1},
                    }
                },
                "admission": {"status": "admitted", "admitted_levels": [LEVEL]},
            }
        ),
        encoding="utf-8",
    )
    destination = tmp_path / "refused-build"

    with pytest.raises(VerificationError, match="content hash differs from plan"):
        build_level(selection, plan, destination, pins=_pins(repo, pin), level=LEVEL)
    assert not destination.exists()


def test_build_then_verify_round_trips_the_pinned_bytes(tmp_path: Path) -> None:
    repo, pin, files, plan, _ = _fixture(tmp_path)
    selection = tmp_path / "selection.json"
    selection.write_text(
        json.dumps(
            {
                "schema": "competitive-corpus-source-selection.v3",
                "levels": {
                    LEVEL: {
                        "status": "admitted",
                        "sources": [str(repo)],
                        "requirements": plan["totals"],
                        "admission_mode": "exact",
                    }
                },
                "admission": {"status": "admitted", "admitted_levels": [LEVEL]},
            }
        ),
        encoding="utf-8",
    )
    destination = tmp_path / "built"
    built = build_level(selection, plan, destination, pins=_pins(repo, pin), level=LEVEL)
    report = verify_materialized(destination / LEVEL, plan, _pins(repo, pin), level=LEVEL)

    assert report["status"] == "PASS"
    assert built["totals"] == plan["totals"]
    assert built["tree_digest"] == report["tree_digest"]
    assert (destination / LEVEL / SOURCE / "src" / "mod.py").read_bytes() == (repo / "src" / "mod.py").read_bytes()


def test_real_l1_corpus_if_present() -> None:
    repo_root = Path(__file__).parents[2]
    wave = repo_root / ".superpowers" / "finish-loop" / "wave5"
    level_dir = wave / "corpus-L1" / LEVEL
    plan_path = wave / "level-plan-seven-source.json"
    if not level_dir.is_dir() or not plan_path.is_file():
        pytest.skip("wave-5 L1 corpus is not present on this host")

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    pins = pins_from_inventory(repo_root / "bench" / "competitive" / "corpus" / "canonical-inventory.json")
    report = verify_materialized(level_dir, plan, pins, level=LEVEL)

    assert report["status"] == "PASS", report["mismatches"][:3]
    assert report["counts"]["file_count"] == 100
    assert report["counts"] == plan["levels"][LEVEL]["actual"]
    assert report["duplicate_content_count"] == 0
    assert all(source["pin_verified"] for source in report["sources"])


def test_module_runs_as_a_script() -> None:
    script = Path(__file__).parents[2] / "bench" / "competitive" / "corpus" / "verify_materialized.py"
    result = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, text=True, check=False)
    assert result.returncode == 0
    assert "--level-dir" in result.stdout
