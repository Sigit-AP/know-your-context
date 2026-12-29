from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

SCHEMA_PATH = Path(__file__).parents[2] / "bench" / "competitive" / "corpus" / "admitted-schema.json"


def _schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def _manifest() -> dict:
    return {
        "schema": "competitive-corpus-admitted.v1",
        "status": "admitted",
        "admission_mode": "exact",
        "source_revisions": [{
            "source_id": "fixture",
            "kind": "git_commit",
            "revision": "a" * 40,
            "verified": True,
            "verification_sha256": "b" * 64,
        }],
        "content_hashes": ["c" * 64],
        "levels": [{
            "level": "L1",
            "requirements": {"file_count": 1, "loc": 2, "bytes": 8},
            "actual_totals": {"file_count": 1, "loc": 2, "bytes": 8},
            "files": [{"source_id": "fixture", "path": "one.txt", "sha256": "c" * 64, "loc": 2, "bytes": 8}],
        }],
    }


def _assert_valid(document: dict) -> None:
    errors = sorted(Draft202012Validator(_schema()).iter_errors(document), key=str)
    assert not errors, errors


def _assert_invalid(document: dict) -> None:
    assert list(Draft202012Validator(_schema()).iter_errors(document))


def test_admitted_manifest_is_distinct_and_valid() -> None:
    document = _manifest()
    _assert_valid(document)
    assert document["schema"] != "competitive-corpus-source-selection.v2"
    assert document["status"] == "admitted"


@pytest.mark.parametrize("field", ["requirements", "actual_totals"])
def test_null_totals_are_rejected(field: str) -> None:
    document = _manifest()
    document["levels"][0][field] = None
    _assert_invalid(document)


def test_missing_per_file_hash_is_rejected() -> None:
    document = _manifest()
    del document["levels"][0]["files"][0]["sha256"]
    _assert_invalid(document)


def test_missing_actual_totals_are_rejected() -> None:
    document = _manifest()
    del document["levels"][0]["actual_totals"]
    _assert_invalid(document)


def test_unverified_source_revision_is_rejected() -> None:
    document = _manifest()
    document["source_revisions"][0]["verified"] = False
    _assert_invalid(document)


def test_duplicate_content_across_levels_is_rejected() -> None:
    document = _manifest()
    second = copy.deepcopy(document["levels"][0])
    second["level"] = "L2"
    document["levels"].append(second)
    document["content_hashes"].append("c" * 64)
    _assert_invalid(document)

    # JSON Schema cannot express uniqueness across nested level arrays; the
    # admission verifier must enforce this cross-level invariant explicitly.
    with pytest.raises(ValueError, match="duplicate file content"):
        _reject_duplicate_content(document)


def _reject_duplicate_content(document: dict) -> None:
    seen: set[str] = set()
    for level in document["levels"]:
        for file in level["files"]:
            digest = file["sha256"]
            if digest in seen:
                raise ValueError(f"duplicate file content: {digest}")
            seen.add(digest)
