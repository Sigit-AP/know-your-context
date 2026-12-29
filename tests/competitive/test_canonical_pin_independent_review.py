"""Independent review tests for canonical pin migration and inventory sync."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest
from bench.competitive.corpus.allocate_global import AllocationError, materialize_global_allocation

ROOT = Path(__file__).parents[2]
CANONICAL = ROOT / "bench/competitive/corpus/canonical-inventory.json"
SELECTION = ROOT / "bench/competitive/corpus/source-selection.json"
EVIDENCE = ROOT / "bench/competitive/corpus/canonical-pin-migration-evidence.json"


def _sources(path: Path) -> dict[str, dict[str, str]]:
    document = json.loads(path.read_text(encoding="utf-8"))
    rows = document.get("sources", document.get("provenance", []))
    return {
        source["source_id"]: {
            key: source[key] for key in ("path", "commit", "tree_sha256")
        }
        for source in rows
    }


def _independent_tree_hash(repo: Path, commit: str) -> str:
    """Recompute the pin without importing the allocator's hashing helper."""
    listing = subprocess.run(
        ["git", "-C", str(repo), "ls-tree", "-rz", "--full-tree", commit],
        check=True,
        capture_output=True,
    ).stdout
    rows: list[tuple[bytes, bytes]] = []
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.split(b"\t", 1)
        mode, kind, object_id = metadata.split()
        assert mode in {b"100644", b"100755", b"120000"}
        assert kind == b"blob"
        name.decode("utf-8", errors="strict")
        data = subprocess.run(
            ["git", "-C", str(repo), "cat-file", "blob", object_id.decode("ascii")],
            check=True,
            capture_output=True,
        ).stdout
        rows.append((name, data))

    digest = hashlib.sha256()
    for name, data in sorted(rows, key=lambda row: row[0]):
        digest.update(name + b"\0" + hashlib.sha256(data).digest())
    return digest.hexdigest()


def test_canonical_inventory_and_selection_copy_are_synchronized():
    assert _sources(CANONICAL) == _sources(SELECTION)
    assert all(len(source["tree_sha256"]) == 64 for source in _sources(CANONICAL).values())
    assert all(
        all(char in "0123456789abcdef" for char in source["tree_sha256"])
        for source in _sources(CANONICAL).values()
    )

    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    evidence_rows = {row["source_id"]: row for row in evidence["sources"]}
    for source_id, source in _sources(CANONICAL).items():
        assert evidence_rows[source_id]["computed_tree_sha256"] == source["tree_sha256"]


def test_independently_recompute_at_least_two_source_digests():
    sources = _sources(CANONICAL)
    for source_id in ("graphify", "codegraph"):
        source = sources[source_id]
        assert _independent_tree_hash(Path(source["path"]), source["commit"]) == source["tree_sha256"]


def test_fail_exit_two_blocks_allocation(tmp_path):
    # Build a negative-control inventory without relying on mutable cache state.
    document = json.loads(CANONICAL.read_text(encoding="utf-8"))
    document["sources"][1]["tree_sha256"] = "0" * 64
    failing_inventory = tmp_path / "failing-inventory.json"
    failing_inventory.write_text(json.dumps(document), encoding="utf-8")
    result = subprocess.run(
        [
            str(ROOT / ".venv/bin/python"),
            "-m",
            "bench.competitive.corpus.allocate_admitted",
            str(failing_inventory),
            "--validate",
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert json.loads(result.stdout)["status"] == "FAIL"

    destination = tmp_path / "must-not-materialize"
    with pytest.raises(AllocationError, match="non-admitted"):
        materialize_global_allocation({"status": "FAIL", "levels": {}}, destination)
    assert not destination.exists()
