from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from bench.competitive.corpus.allocate_global import (
    AllocationError,
    materialize_global_allocation,
    plan_global_allocation,
)


def _repo(root: Path, name: str, files: dict[str, str]) -> tuple[Path, str]:
    path = root / name
    path.mkdir()
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.name", "Test"], check=True)
    for filename, content in files.items():
        target = path / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    subprocess.run(["git", "-C", str(path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(path), "commit", "-qm", "fixture"], check=True)
    commit = subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()
    return path, commit


def _inventory(path: Path, sources: list[tuple[str, Path, str]], requirements: dict[str, dict[str, int]]) -> Path:
    path.write_text(
        json.dumps(
            {
                "policy_version": "test-v1",
                "sources": [{"source_id": sid, "path": str(repo), "commit": commit} for sid, repo, commit in sources],
                "requirements": requirements,
            }
        ),
        encoding="utf-8",
    )
    return path


def _requirements(levels: tuple[str, ...], file_count: int = 1) -> dict[str, dict[str, int]]:
    return {level: {"file_count": file_count, "loc": 1, "bytes": 2} for level in levels}


def test_reserves_l4_before_residual_levels_and_reports_hashes(tmp_path: Path) -> None:
    repo, commit = _repo(tmp_path, "repo", {f"f{i}.txt": f"{i}\n" for i in range(4)})
    inventory = _inventory(
        tmp_path / "inventory.json", [("repo", repo, commit)], _requirements(("L1", "L2", "L3", "L4"))
    )

    plan = plan_global_allocation(inventory)

    assert plan["status"] == "ADMITTED"
    assert list(plan["levels"]) == ["L4", "L3", "L2", "L1"]
    assert all(plan["levels"][level]["lower_bound"] for level in plan["levels"])
    assert plan["global_uniqueness_hash"]
    assert plan["manifest_hash"]
    assert len({h for level in plan["levels"].values() for h in level["selected_content_hashes"]}) == 4


def test_l4_shortage_blocks_without_spending_pool_on_l1_l3(tmp_path: Path) -> None:
    repo, commit = _repo(tmp_path, "repo", {"only.txt": "x\n"})
    requirements = _requirements(("L1", "L2", "L3", "L4"))
    requirements["L4"] = {"file_count": 2, "loc": 2, "bytes": 4}
    inventory = _inventory(tmp_path / "inventory.json", [("repo", repo, commit)], requirements)

    plan = plan_global_allocation(inventory)

    assert plan["status"] == "BLOCKED"
    assert plan["levels"]["L4"]["status"] == "INSUFFICIENT_UNIQUE_CAPACITY"
    assert plan["levels"]["L4"]["deficits"] == {"file_count": 1, "loc": 1, "bytes": 2}
    assert "L1" not in plan["levels"]


@pytest.mark.parametrize("escalation", [("L4", "L5"), ("L4", "L6")])
def test_unavailable_escalation_is_refused(tmp_path: Path, escalation: tuple[str, str]) -> None:
    repo, commit = _repo(tmp_path, "repo", {"one.txt": "x\n", "two.txt": "y\n"})
    levels = ("L1", "L2", "L3", escalation[0], escalation[1])
    inventory = _inventory(tmp_path / "inventory.json", [("repo", repo, commit)], _requirements(levels, 1))

    plan = plan_global_allocation(inventory, requested_levels=levels)

    assert plan["status"] == "BLOCKED"
    assert plan["levels"][escalation[1]]["status"] == "INSUFFICIENT_UNIQUE_CAPACITY"
    assert plan["levels"][escalation[1]]["deficits"] == {"file_count": 3, "loc": 3, "bytes": 6}
    assert "L1" not in plan["levels"]


def test_atomic_materialization_preserves_previous_generation_on_failed_plan(tmp_path: Path) -> None:
    repo, commit = _repo(tmp_path, "repo", {"one.txt": "x\n", "two.txt": "y\n", "three.txt": "z\n", "four.txt": "w\n"})
    inventory = _inventory(
        tmp_path / "inventory.json", [("repo", repo, commit)], _requirements(("L1", "L2", "L3", "L4"))
    )
    plan = plan_global_allocation(inventory)
    destination = tmp_path / "published"
    destination.mkdir()
    (destination / "sentinel").write_text("old", encoding="utf-8")

    published = materialize_global_allocation(plan, destination)

    assert published["manifest_hash"]
    assert (destination / "manifest.json").is_file()
    assert not (destination / "sentinel").exists()
    assert (
        json.loads((destination / "manifest.json").read_text())["global_uniqueness_hash"]
        == plan["global_uniqueness_hash"]
    )

    with pytest.raises(AllocationError, match="non-admitted"):
        materialize_global_allocation({**plan, "status": "BLOCKED"}, destination)
    assert (destination / "manifest.json").is_file()
