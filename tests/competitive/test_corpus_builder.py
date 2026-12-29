import json
from pathlib import Path

import pytest
from bench.competitive.corpus_builder import MaterializationError, materialize_corpus


def test_materializes_real_tree_with_deterministic_provenance(tmp_path: Path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "a.py").write_text("print('a')\n", encoding="utf-8")
    (source / "nested.md").write_text("# Notes\n", encoding="utf-8")
    destination = tmp_path / "out"

    manifest = materialize_corpus(
        "L1", [source], destination, requirements={"file_count": 2, "loc": 2, "bytes": 19}
    )

    assert manifest["level"] == "L1"
    assert manifest["totals"] == {"file_count": 2, "loc": 2, "bytes": 19}
    assert manifest["sources"][0]["path"] == str(source.resolve())
    assert manifest["sources"][0]["commit"] == "not-a-git-source"
    assert [entry["path"] for entry in manifest["files"]] == ["a.py", "nested.md"]
    assert json.loads((destination / "manifest.json").read_text()) == manifest


def test_fails_closed_and_does_not_write_manifest_when_requirements_are_short(tmp_path: Path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "real.py").write_text("x = 1\n", encoding="utf-8")
    destination = tmp_path / "out"

    with pytest.raises(MaterializationError, match="requirements"):
        materialize_corpus("L1", [source], destination, requirements={"file_count": 2, "loc": 2, "bytes": 99})
    assert not (destination / "manifest.json").exists()


def test_rejects_empty_duplicate_and_padding_files(tmp_path: Path):
    for name, files, message in (
        ("empty", {"empty.py": b""}, "empty"),
        ("duplicate", {"one.py": b"x = 1\n", "two.py": b"x = 1\n"}, "duplicate"),
        ("padding", {"pad.txt": b"same\nsame\nsame\nsame\n"}, "padding"),
    ):
        source = tmp_path / name
        source.mkdir()
        for filename, content in files.items():
            (source / filename).write_bytes(content)
        with pytest.raises(MaterializationError, match=message):
            materialize_corpus(
                "L1",
                [source],
                tmp_path / (name + "-out"),
                requirements={"file_count": 0, "loc": 0, "bytes": 0},
            )


def test_accepts_explicit_tar_archive_and_rejects_duplicate_source_paths(tmp_path: Path):
    import tarfile

    source = tmp_path / "source"
    source.mkdir()
    (source / "one.txt").write_text("one\n", encoding="utf-8")
    archive = tmp_path / "source.tar"
    with tarfile.open(archive, "w") as tar:
        tar.add(source / "one.txt", arcname="one.txt")

    with pytest.raises(MaterializationError, match="duplicate"):
        materialize_corpus(
            "L1",
            [source, archive],
            tmp_path / "out",
            requirements={"file_count": 0, "loc": 0, "bytes": 0},
        )


def test_lower_bound_admission_records_actual_totals_without_exact_claim(tmp_path: Path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "a.py").write_text("print('a')\n", encoding="utf-8")
    (source / "nested.md").write_text("# Notes\n", encoding="utf-8")

    manifest = materialize_corpus(
        "L1", [source], tmp_path / "out",
        requirements={"file_count": 1, "loc": 1, "bytes": 1},
        admission_mode="lower_bound",
    )

    assert manifest["totals"] == {"file_count": 2, "loc": 2, "bytes": 19}
    assert manifest["requirements"] == {"file_count": 1, "loc": 1, "bytes": 1}
    assert manifest["admission_mode"] == "lower_bound"
    assert manifest["exact"] is False


def test_lower_bound_admission_still_fails_when_minimum_is_not_met(tmp_path: Path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "real.py").write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(MaterializationError, match="minimum"):
        materialize_corpus(
            "L1", [source], tmp_path / "out",
            requirements={"file_count": 2, "loc": 2, "bytes": 99},
            admission_mode="lower_bound",
        )
