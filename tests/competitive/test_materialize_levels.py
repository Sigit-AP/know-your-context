from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from bench.competitive.corpus.materialize_levels import materialize_levels
from bench.competitive.corpus_builder import MaterializationError


def _source(root: Path, name: str, text: str = "one\ntwo\nthree\n") -> Path:
    source = root / name
    source.mkdir()
    (source / "sample.txt").write_text(text, encoding="utf-8")
    return source


def _selection(path: Path, sources: list[Path], *, level: str = "L1") -> None:
    path.write_text(
        json.dumps(
            {
                "levels": {
                    level: {
                        "sources": [str(source) for source in sources],
                        "requirements": {"file_count": 1, "loc": 3, "bytes": 14},
                    }
                }
            }
        ),
        encoding="utf-8",
    )


def test_current_source_selection_proposal_is_admission_pending_before_destination_touch(
    tmp_path: Path,
) -> None:
    proposal = Path(__file__).parents[2] / "bench" / "competitive" / "corpus" / "source-selection.json"
    destination = tmp_path / "corpus"
    destination.mkdir()
    sentinel = destination / "sentinel.txt"
    sentinel.write_text("untouched", encoding="utf-8")

    with pytest.raises(MaterializationError, match="admission_pending"):
        materialize_levels(proposal, destination)

    assert sentinel.read_text(encoding="utf-8") == "untouched"


def test_missing_selection_fails_closed(tmp_path: Path) -> None:
    with pytest.raises(MaterializationError, match="missing"):
        materialize_levels(tmp_path / "selection.json", tmp_path / "corpus")


@pytest.mark.parametrize("level", ["L5", "L6"])
def test_l5_and_l6_are_blocked(tmp_path: Path, level: str) -> None:
    source = _source(tmp_path, "source")
    selection = tmp_path / "selection.json"
    _selection(selection, [source], level=level)

    with pytest.raises(MaterializationError, match="not materializable"):
        materialize_levels(selection, tmp_path / "corpus")
    assert not (tmp_path / "corpus").exists()


def test_any_level_failure_does_not_publish_partial_levels(tmp_path: Path) -> None:
    source = _source(tmp_path, "source")
    selection = tmp_path / "selection.json"
    selection.write_text(
        json.dumps(
            {
                "levels": {
                    "L1": {
                        "sources": [str(source)],
                        "requirements": {"file_count": 1, "loc": 3, "bytes": 14},
                    },
                    "L2": {
                        "sources": [str(tmp_path / "does-not-exist")],
                        "requirements": {"file_count": 1, "loc": 3, "bytes": 14},
                    },
                }
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(MaterializationError, match="missing source"):
        materialize_levels(selection, tmp_path / "corpus")
    assert not (tmp_path / "corpus").exists()


def test_level_manifest_preserves_source_provenance(tmp_path: Path) -> None:
    source = _source(tmp_path, "source")
    selection = tmp_path / "selection.json"
    _selection(selection, [source])

    result = materialize_levels(selection, tmp_path / "corpus")

    assert result["L1"]["level"] == "L1"
    manifest = json.loads((tmp_path / "corpus" / "L1" / "manifest.json").read_text())
    assert manifest["sources"][0]["path"] == str(source.resolve())
    assert manifest["files"][0]["path"] == "sample.txt"
    assert manifest["files"][0]["sha256"]


def test_cli_help_from_repo_root() -> None:
    script = Path(__file__).parents[2] / "bench" / "competitive" / "corpus" / "materialize_levels.py"
    result = subprocess.run(
        [sys.executable, str(script), "--help"],
        cwd=script.parents[3],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "Materialize an admitted competitive corpus selection" in result.stdout

