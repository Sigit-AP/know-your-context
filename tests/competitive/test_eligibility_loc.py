"""TDD for per-file ``loc`` backfill from real pinned Git blobs.

The backfill only re-reads the committed blobs the wave-1 eligibility artifacts
already name; it re-decides nothing. Imports are lazy inside each test so a
missing implementation is a genuine RED failure, not a collection error.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from importlib import import_module
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

MODULE = "bench.competitive.corpus.eligibility_loc"
REAL_GRAPHIFY = Path("/root/src/graphify")
REAL_GRAPHIFY_PIN = "10130e79ed9caf8f60d998073e097531eaa1a395"
REAL_CODEGRAPH = Path("/root/src/codegraph")
REAL_CODEGRAPH_PIN = "c30696703dcc01814d2531e24481fcbdd33572f7"


def backfill_module():
    return import_module(MODULE)


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    source = tmp_path / "source"
    source.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(source)], check=True, capture_output=True)
    _git(source, "config", "user.email", "loc@test.invalid")
    _git(source, "config", "user.name", "Loc Test")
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


def blob_oid(repo: Path, path: str) -> str:
    return _git(repo, "rev-parse", f"HEAD:{path}").strip()


def records_document(
    repo: Path,
    eligible: dict[str, bytes | None] | None = None,
    *,
    excluded: dict[str, bytes] | None = None,
    style: str = "graphify",
    pin: str | None = None,
    head: str | None = None,
) -> dict:
    """Build an eligibility document in one of the two real wave-1 shapes.

    ``eligible`` values may be ``None`` to mean "the real blob at HEAD" (the
    honest case) or explicit bytes (a tampered claim for negative tests).
    ``style="graphify"`` uses classification/bytes, ``style="codegraph"`` uses
    status/size_bytes and git_blob_oid, so genericness is actually exercised.
    """
    files = []
    for path, claimed in (eligible or {}).items():
        data = (repo / path).read_bytes() if claimed is None else claimed
        entry: dict[str, Any] = {
            "path": path,
            "sha256": hashlib.sha256(data).hexdigest(),
            "git_mode": "100644",
        }
        if style == "graphify":
            entry.update({"classification": "eligible_internal_ingestion", "bytes": len(data)})
            entry["git_blob"] = blob_oid(repo, path)
        else:
            entry.update({"status": "eligible_internal_ingestion", "size_bytes": len(data)})
            entry["git_blob_oid"] = blob_oid(repo, path)
        files.append(entry)
    for path, data in (excluded or {}).items():
        entry: dict[str, Any] = {"path": path, "sha256": hashlib.sha256(data).hexdigest()}
        if style == "graphify":
            entry.update({"classification": "exclude", "bytes": len(data)})
        else:
            entry.update({"status": "exclude", "size_bytes": len(data)})
        files.append(entry)
    document = {"source_id": "fixture", "files": files}
    if head is not None:
        document["head"] = head
    return document


def backfill(repo: Path, pin: str, document: dict, source_id: str = "fixture") -> dict:
    return backfill_module().backfill(source_id, repo, pin, document)


def by_path(document: dict) -> dict[str, dict]:
    return {record["path"]: record for record in document["files"]}


def test_loc_is_raw_newline_count(repo: Path) -> None:
    payloads = {
        "src/lf.py": b"a\nb\n",
        "src/no_trailing.py": b"a\nb",
        "src/crlf.py": b"a\r\nb\r\n",
        "src/no_newline.py": b"a = 1",
        "src/cr_only.py": b"a\rb",
        "src/empty_but_eligible.py": b"",
    }
    pin = commit(repo, payloads)
    document = backfill(repo, pin, records_document(repo, payloads))
    records = by_path(document)
    assert records["src/lf.py"]["loc"] == 2
    assert records["src/no_trailing.py"]["loc"] == 1
    assert records["src/crlf.py"]["loc"] == 2
    # splitlines() would report 2 for "a\rb"; the allocator convention counts b"\n" only.
    assert records["src/cr_only.py"]["loc"] == 0
    assert len(b"a\rb".splitlines()) == 2
    assert records["src/no_newline.py"]["loc"] == 0
    assert records["src/empty_but_eligible.py"]["loc"] == 0
    assert document["totals"]["loc"] == 5
    assert document["totals"]["bytes"] == sum(len(data) for data in payloads.values())
    assert document["totals"]["file_count"] == len(payloads)


def test_non_utf8_bytes_still_get_a_correct_newline_count(repo: Path) -> None:
    payloads = {
        "assets/latin1.txt": b"caf\xe9\n\xff\xfe\n",
        "assets/binaryish.bin": b"\x89PNG\r\n\x1a\n\x00\x00\n",
        "assets/utf16-ish.txt": b"a\x00b\x00\n",
    }
    pin = commit(repo, payloads)
    records = by_path(backfill(repo, pin, records_document(repo, payloads)))
    for path, data in payloads.items():
        assert records[path]["loc"] == data.count(b"\n"), path
        assert records[path]["bytes"] == len(data), path
    with pytest.raises(UnicodeDecodeError):
        payloads["assets/latin1.txt"].decode("utf-8")


def test_sha256_mismatch_fails_closed_and_names_the_path(repo: Path) -> None:
    pin = commit(repo, {"src/good.py": b"x = 1\n", "src/bad.py": b"y = 2\n"})
    document = records_document(repo, {"src/good.py": None, "src/bad.py": b"tampered\n"})
    with pytest.raises(backfill_module().LocBackfillError, match="src/bad.py"):
        backfill(repo, pin, document)


def test_byte_mismatch_fails_closed_and_names_the_path(repo: Path) -> None:
    pin = commit(repo, {"src/good.py": b"x = 1\n", "src/bad.py": b"y = 2\n"})
    document = records_document(repo, {"src/good.py": None, "src/bad.py": None})
    for record in document["files"]:
        if record["path"] == "src/bad.py":
            # Correct digest, wrong declared size: only the byte check can catch this.
            record["bytes" if "bytes" in record else "size_bytes"] = 999
    with pytest.raises(backfill_module().LocBackfillError, match="src/bad.py"):
        backfill(repo, pin, document)


def test_blob_oid_mismatch_fails_closed(repo: Path) -> None:
    pin = commit(repo, {"src/a.py": b"a\n", "src/b.py": b"b\n"})
    document = records_document(repo, {"src/a.py": None})
    document["files"][0]["git_blob"] = blob_oid(repo, "src/b.py")
    with pytest.raises(backfill_module().LocBackfillError, match="src/a.py"):
        backfill(repo, pin, document)


def test_refuses_pinned_head_mismatch(repo: Path) -> None:
    pin = commit(repo, {"src/a.py": b"a\n"})
    document = records_document(repo, {"src/a.py": None})
    with pytest.raises(backfill_module().LocBackfillError, match="pinned commit mismatch"):
        backfill(repo, "0" * 40, document)
    assert pin != "0" * 40


def test_refuses_dirty_worktree(repo: Path) -> None:
    pin = commit(repo, {"src/a.py": b"a\n"})
    document = records_document(repo, {"src/a.py": None})
    (repo / "src" / "untracked.py").write_bytes(b"z = 3\n")
    with pytest.raises(backfill_module().LocBackfillError, match="dirty"):
        backfill(repo, pin, document)


def test_refuses_path_absent_at_pin(repo: Path) -> None:
    pin = commit(repo, {"src/a.py": b"a\n"})
    document = records_document(repo, {"src/a.py": None})
    document["files"].append(
        {
            "path": "src/ghost.py",
            "sha256": hashlib.sha256(b"ghost\n").hexdigest(),
            "bytes": 6,
            "classification": "eligible_internal_ingestion",
        }
    )
    with pytest.raises(backfill_module().LocBackfillError, match="src/ghost.py"):
        backfill(repo, pin, document)


def test_unreadable_blob_is_refused_never_fabricates_loc(repo: Path) -> None:
    """An object that cannot be read must fail, so no loc is ever defaulted."""
    module = backfill_module()
    pin = commit(repo, {"src/a.py": b"a\n", "src/b.py": b"b\n"})
    with pytest.raises(module.LocBackfillError, match="missing"):
        module.read_blobs(repo, ["0123456789abcdef0123456789abcdef01234567"])
    # The tree still resolves b.py, so only the dedicated reader sees the absent object.
    assert module.pinned_path_index(repo, pin)["src/b.py"] == blob_oid(repo, "src/b.py")
    document = records_document(repo, {"src/a.py": None, "src/b.py": None})
    document["files"][1]["sha256"] = hashlib.sha256(b"different\n").hexdigest()
    with pytest.raises(module.LocBackfillError, match="src/b.py"):
        backfill(repo, pin, document)


def test_only_already_eligible_records_are_consumed(repo: Path) -> None:
    payloads = {"src/a.py": b"a\n", "vendor/blob.js": b"v\n"}
    pin = commit(repo, payloads)
    document = records_document(repo, {"src/a.py": None}, excluded={"vendor/blob.js": b"v\n"})
    result = backfill(repo, pin, document)
    assert [record["path"] for record in result["files"]] == ["src/a.py"]
    assert result["eligible_record_count"] == 1


def test_unknown_status_or_bad_sha_shape_is_refused(repo: Path) -> None:
    pin = commit(repo, {"src/a.py": b"a\n"})
    module = backfill_module()
    document = records_document(repo, {"src/a.py": None})
    document["files"][0]["classification"] = "maybe"
    with pytest.raises(module.LocBackfillError):
        backfill(repo, pin, document)
    document = records_document(repo, {"src/a.py": None})
    document["files"][0]["sha256"] = document["files"][0]["sha256"].upper()
    with pytest.raises(module.LocBackfillError):
        backfill(repo, pin, document)


def test_refuses_records_document_declaring_a_different_head(repo: Path) -> None:
    pin = commit(repo, {"src/a.py": b"a\n"})
    document = records_document(repo, {"src/a.py": None}, head="1" * 40)
    with pytest.raises(backfill_module().LocBackfillError, match="head"):
        backfill(repo, pin, document)


def test_output_is_deterministic_and_codegraph_shaped_input_works(tmp_path: Path) -> None:
    files = {"src/b.py": b"b\nb\n", "src/a.py": b"a\n", "tests/t.py": b"t\n"}
    documents = []
    for name, order, style in (
        ("first", list(files), "graphify"),
        ("second", list(reversed(list(files))), "codegraph"),
    ):
        source = tmp_path / name
        source.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main", str(source)], check=True, capture_output=True)
        _git(source, "config", "user.email", "loc@test.invalid")
        _git(source, "config", "user.name", "Loc Test")
        _git(source, "config", "commit.gpgsign", "false")
        pin = commit(source, {path: files[path] for path in order})
        document = records_document(source, {path: None for path in order}, style=style)
        documents.append(backfill(source, pin, document))

    first, second = documents
    assert first["files"] == second["files"]
    paths = [record["path"] for record in first["files"]]
    assert paths == sorted(paths, key=lambda path: path.encode("utf-8"))
    for record in first["files"]:
        assert set(record) == {"source_id", "path", "sha256", "bytes", "loc"}
        assert isinstance(record["loc"], int) and record["loc"] <= record["bytes"]


def test_records_are_directly_consumable_by_the_nested_planner(repo: Path) -> None:
    payloads = {"src/a.py": b"a = 1\nb = 2\n", "src/b.py": b"c = 3\n", "src/empty.py": b""}
    pin = commit(repo, payloads)
    document = backfill(repo, pin, records_document(repo, payloads))
    planner = import_module("bench.competitive.corpus.nested_plan")
    # A zero-byte eligible record cannot enter the planner; it is reported, not hidden.
    assert document["zero_byte_paths"] == ["src/empty.py"]
    with pytest.raises(ValueError, match="nonempty"):
        planner.plan_nested(document["files"], {"L1": {"file_count": 0, "loc": 0, "bytes": 0}})
    usable = [record for record in document["files"] if record["bytes"] > 0]
    plan = planner.plan_nested(usable, {"L1": {"file_count": 2, "loc": 3, "bytes": 3}})
    assert plan["levels"]["L1"]["status"] == "PLANNED"
    assert plan["levels"]["L1"]["actual"]["loc"] == 3


def test_cli_writes_artifact_and_returns_2_on_failure(repo: Path, tmp_path: Path) -> None:
    module = backfill_module()
    pin = commit(repo, {"src/a.py": b"a\nb\n"})
    records_path = tmp_path / "fixture-eligibility.json"
    records_path.write_text(
        json.dumps(records_document(repo, {"src/a.py": None}), indent=2), encoding="utf-8"
    )
    destination = tmp_path / "out" / "loc.json"
    assert module.main(
        [
            "--source-id", "fixture",
            "--repo", str(repo),
            "--expected-head", pin,
            "--records", str(records_path),
            "--json", str(destination),
        ]
    ) == 0
    document = json.loads(destination.read_text(encoding="utf-8"))
    assert document["schema"] == module.SCHEMA
    assert document["source_id"] == "fixture"
    assert document["head"] == pin
    assert document["files"] == [
        {
            "source_id": "fixture",
            "path": "src/a.py",
            "sha256": hashlib.sha256(b"a\nb\n").hexdigest(),
            "bytes": 4,
            "loc": 2,
        }
    ]
    assert document["totals"] == {"file_count": 1, "bytes": 4, "loc": 2}
    assert module.main(
        [
            "--source-id", "fixture",
            "--repo", str(repo),
            "--expected-head", "0" * 40,
            "--records", str(records_path),
            "--json", str(tmp_path / "bad.json"),
        ]
    ) == 2
    assert not (tmp_path / "bad.json").exists()


@pytest.mark.skipif(not (REAL_GRAPHIFY / ".git").exists(), reason="pinned graphify source is absent")
def test_real_graphify_eligible_records_get_honest_loc() -> None:
    module = backfill_module()
    records_path = Path(
        "/root/know-your-context/.superpowers/finish-loop/wave1/graphify-eligibility.json"
    )
    if not records_path.exists():
        pytest.skip("wave-1 graphify eligibility artifact is absent")
    document = module.backfill(
        "graphify",
        REAL_GRAPHIFY,
        REAL_GRAPHIFY_PIN,
        json.loads(records_path.read_text(encoding="utf-8")),
    )
    assert document["head"] == REAL_GRAPHIFY_PIN
    assert document["eligible_record_count"] == 748
    assert len(document["files"]) == 748
    assert document["totals"]["loc"] > 0
    assert all(record["source_id"] == "graphify" for record in document["files"])


@pytest.mark.skipif(not (REAL_CODEGRAPH / ".git").exists(), reason="pinned codegraph source is absent")
def test_real_codegraph_eligible_records_get_honest_loc() -> None:
    module = backfill_module()
    records_path = Path(
        "/root/know-your-context/.superpowers/finish-loop/wave1/codegraph-eligibility.json"
    )
    if not records_path.exists():
        pytest.skip("wave-1 codegraph eligibility artifact is absent")
    document = module.backfill(
        "codegraph",
        REAL_CODEGRAPH,
        REAL_CODEGRAPH_PIN,
        json.loads(records_path.read_text(encoding="utf-8")),
    )
    assert document["head"] == REAL_CODEGRAPH_PIN
    assert document["eligible_record_count"] == 1567
    assert len(document["files"]) == 1567
    assert document["totals"]["loc"] > 0
