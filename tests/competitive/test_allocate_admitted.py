from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest
from bench.competitive.corpus.allocate_admitted import (
    AllocationError,
    _tree_hash,
    allocate_admitted,
    main,
    validate_source_inventory,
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
        target.write_text(content)
    subprocess.run(["git", "-C", str(path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(path), "commit", "-qm", "fixture"], check=True)
    return path, subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()


def _inventory(path: Path, sources: list[tuple[str, Path, str]], requirements: dict[str, dict[str, int]]) -> Path:
    document = {
        "schema": "competitive-corpus-source-inventory.v1",
        "sources": [
            {"source_id": source_id, "path": str(source), "commit": commit} for source_id, source, commit in sources
        ],
        "requirements": requirements,
    }
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_allocates_whole_real_files_globally_in_level_order(tmp_path: Path) -> None:
    first, first_commit = _repo(tmp_path, "z-source", {"z.txt": "z\n", "shared.txt": "same\n"})
    second, second_commit = _repo(tmp_path, "a-source", {"a.txt": "a\n", "shared.txt": "same\n"})
    inventory = _inventory(
        tmp_path / "inventory.json",
        [("z", first, first_commit), ("a", second, second_commit)],
        {level: {"file_count": 1, "loc": 1, "bytes": 2} for level in ("L1", "L2", "L3")},
    )

    result = allocate_admitted(inventory, tmp_path / "out")

    assert [entry["level"] for entry in result["levels"]] == ["L1", "L2", "L3"]
    assert [entry["files"][0]["path"] for entry in result["levels"]] == ["a.txt", "shared.txt", "z.txt"]
    assert len(result["content_hashes"]) == 3
    assert [entry["actual_totals"]["bytes"] for entry in result["levels"]] == [2, 5, 2]
    assert (tmp_path / "out" / "L1" / "a" / "a.txt").read_text() == "a\n"


def test_excludes_empty_files_with_rejected_provenance(tmp_path: Path) -> None:
    source, commit = _repo(
        tmp_path,
        "source",
        {"__init__.py": "", "c.txt": "ccc\n", "a.txt": "a\n", "b.txt": "bb\n"},
    )
    inventory = _inventory(
        tmp_path / "inventory.json",
        [("source", source, commit)],
        {level: {"file_count": 1, "loc": 1, "bytes": 2} for level in ("L1", "L2", "L3")},
    )
    destination = tmp_path / "out"

    result = allocate_admitted(inventory, destination)

    assert [entry["files"][0]["path"] for entry in result["levels"]] == ["a.txt", "b.txt", "c.txt"]
    assert result["rejected_files"] == [
        {
            "source_id": "source",
            "path": "__init__.py",
            "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            "bytes": 0,
            "loc": 0,
            "reason": "empty_file",
        }
    ]
    assert not list(destination.rglob("__init__.py"))
    assert (destination / "L3" / "c.txt").read_text() == "ccc\n"
    assert allocate_admitted(inventory, destination) == result


def test_fails_closed_when_a_later_level_cannot_meet_minimum(tmp_path: Path) -> None:
    source, commit = _repo(tmp_path, "source", {"one.txt": "one\n"})
    inventory = _inventory(
        tmp_path / "inventory.json",
        [("source", source, commit)],
        {
            "L1": {"file_count": 1, "loc": 1, "bytes": 4},
            "L2": {"file_count": 1, "loc": 1, "bytes": 4},
            "L3": {"file_count": 1, "loc": 1, "bytes": 4},
        },
    )
    destination = tmp_path / "out"

    with pytest.raises(AllocationError, match="L2"):
        allocate_admitted(inventory, destination)
    assert not destination.exists()


def test_rejects_changed_pinned_repository(tmp_path: Path) -> None:
    source, commit = _repo(tmp_path, "source", {"one.txt": "one\n"})
    (source / "new.txt").write_text("new\n")
    inventory = _inventory(
        tmp_path / "inventory.json",
        [("source", source, commit)],
        {level: {"file_count": 1, "loc": 1, "bytes": 4} for level in ("L1", "L2", "L3")},
    )

    with pytest.raises(AllocationError, match="pinned commit"):
        allocate_admitted(inventory, tmp_path / "out")


def test_tree_hash_uses_exact_path_bytes_and_blob_digests() -> None:
    files = [(os.fsdecode(b"\xff"), b"one"), (os.fsdecode(b"\x80"), b"two")]
    expected = hashlib.sha256(
        b"".join(
            path_bytes + b"\0" + hashlib.sha256(data).digest()
            for path_bytes, data in sorted(
                ((os.fsencode(path), data) for path, data in files), key=lambda item: item[0]
            )
        )
    ).hexdigest()

    assert _tree_hash(files) == expected


def test_rejects_invalid_63_character_tree_hash_pin(tmp_path: Path) -> None:
    source, commit = _repo(tmp_path, "source", {"one.txt": "one\n"})
    inventory = _inventory(
        tmp_path / "inventory.json",
        [("source", source, commit)],
        {level: {"file_count": 1, "loc": 1, "bytes": 4} for level in ("L1", "L2", "L3")},
    )
    document = json.loads(inventory.read_text())
    document["sources"][0]["tree_sha256"] = "a" * 63
    inventory.write_text(json.dumps(document))

    with pytest.raises(AllocationError, match="invalid tree hash pin"):
        allocate_admitted(inventory, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_validate_cli_returns_zero_for_pass(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source, commit = _repo(tmp_path, "source", {"one.txt": "one\\n"})
    inventory = _inventory(
        tmp_path / "inventory.json",
        [("source", source, commit)],
        {level: {"file_count": 1, "loc": 1, "bytes": 4} for level in ("L1", "L2", "L3")},
    )

    assert main([str(inventory), "--validate"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "PASS"


def test_validate_cli_returns_nonzero_for_fail_and_preserves_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source, commit = _repo(tmp_path, "source", {"one.txt": "one\\n"})
    inventory = _inventory(
        tmp_path / "inventory.json",
        [("source", source, commit)],
        {level: {"file_count": 1, "loc": 1, "bytes": 4} for level in ("L1", "L2", "L3")},
    )
    document = json.loads(inventory.read_text())
    document["sources"][0]["tree_sha256"] = "0" * 64
    inventory.write_text(json.dumps(document))

    assert main([str(inventory), "--validate"]) == 2
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "FAIL"
    assert report["sources"][0]["status"] == "FAIL"


def test_validate_cli_returns_nonzero_for_malformed_inventory(tmp_path: Path) -> None:
    inventory = tmp_path / "inventory.json"
    inventory.write_text("not json")

    with pytest.raises(SystemExit) as exc_info:
        main([str(inventory), "--validate"])

    assert exc_info.value.code != 0


def test_validates_all_real_pins_without_allocating(tmp_path: Path) -> None:
    source, commit = _repo(tmp_path, "source", {"one.txt": "one\n", "two.txt": "two\n"})
    files = [("one.txt", b"one\n"), ("two.txt", b"two\n")]
    document = {
        "sources": [{
            "source_id": "source",
            "path": str(source),
            "commit": commit,
            "tree_sha256": _tree_hash(files),
        }],
        "requirements": {level: {"file_count": 1, "loc": 1, "bytes": 4} for level in ("L1", "L2", "L3")},
    }
    inventory = tmp_path / "inventory.json"
    inventory.write_text(json.dumps(document))

    report = validate_source_inventory(inventory)

    assert report["status"] == "PASS"
    assert report["sources"][0]["status"] == "PASS"
    assert not (tmp_path / "out").exists()
