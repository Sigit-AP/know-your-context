"""Tests for the four-source (pm-skills, rtk, skills, superpowers) eligibility engine.

The engine is additive; every test imports it lazily so a missing module is a
genuine RED failure instead of a collection error. Synthetic Git fixtures prove
each rule fires and each refusal path holds; one opt-in integration test proves
the real pinned trees reproduce the recorded counts.
"""

from __future__ import annotations

import json
import subprocess
import sys
from importlib import import_module
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

MODULE = "bench.competitive.corpus.four_source_eligibility"
INVENTORY = Path(__file__).resolve().parents[2] / "bench/competitive/corpus/canonical-inventory.json"


def engine():
    return import_module(MODULE)


def planner():
    return import_module("bench.competitive.corpus.fair_share_plan")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    source = tmp_path / "source"
    source.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(source)], check=True, capture_output=True)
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


def classify(source_id: str, path: str, data: bytes) -> tuple[str, str]:
    return engine().classify(source_id, path, data, "100644")


def by_path(document: dict) -> dict[str, dict]:
    return {record["path"]: record for record in document["files"]}


# --------------------------------------------------------------------------- pins


def test_every_pinned_source_is_registered_with_a_full_pin() -> None:
    sources = engine().SOURCES
    assert set(sources) == {"pm-skills", "rtk", "skills", "superpowers"}
    for source_id, spec in sources.items():
        assert len(spec.pinned_commit) == 40, source_id
        assert len(spec.tree_sha256) == 64, source_id
        assert spec.tracked_file_count > 0, source_id
        assert spec.repo.is_absolute(), source_id


def test_module_pins_match_the_canonical_inventory() -> None:
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    recorded = {source["source_id"]: source for source in inventory["sources"]}
    for source_id, spec in engine().SOURCES.items():
        assert recorded[source_id]["commit"] == spec.pinned_commit, source_id
        assert recorded[source_id]["tree_sha256"] == spec.tree_sha256, source_id
        assert recorded[source_id]["path"] == str(spec.repo), source_id


def test_tree_hash_algorithm_matches_the_inventory_convention(repo: Path) -> None:
    head = commit(repo, {"a.txt": b"one\n", "b/c.txt": b"two\n"})
    spec = engine().fixture_spec("skills", repo, head, tracked_file_count=2, tree_sha256="0" * 64)
    entries = engine().pinned_tree(spec, verify_pins=False)
    # Independent recomputation of git-blob-path-sha256-v1: path, NUL, sha256(blob).
    import hashlib

    digest = hashlib.sha256()
    for entry in sorted(entries, key=lambda item: item["path"].encode("utf-8")):
        digest.update(entry["path"].encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(entry["data"]).digest())
    assert engine().tree_sha256(entries) == digest.hexdigest()


# ------------------------------------------------------------------ refusals


def test_refuses_pinned_head_mismatch(repo: Path) -> None:
    commit(repo, {"a.txt": b"x\n"})
    spec = engine().fixture_spec("skills", repo, "0" * 40, tracked_file_count=1, tree_sha256="0" * 64)
    with pytest.raises(engine().EligibilityError, match="pinned commit mismatch"):
        engine().pinned_tree(spec)


def test_refuses_dirty_worktree(repo: Path) -> None:
    head = commit(repo, {"a.txt": b"x\n"})
    (repo / "untracked.txt").write_bytes(b"y\n")
    spec = engine().fixture_spec("skills", repo, head, tracked_file_count=1, tree_sha256="0" * 64)
    with pytest.raises(engine().EligibilityError, match="dirty"):
        engine().pinned_tree(spec)


def test_refuses_tracked_count_drift(repo: Path) -> None:
    head = commit(repo, {"a.txt": b"x\n", "b.txt": b"y\n"})
    spec = engine().fixture_spec("skills", repo, head, tracked_file_count=3, tree_sha256="0" * 64)
    with pytest.raises(engine().EligibilityError, match="tracked file count"):
        engine().pinned_tree(spec)


def test_refuses_tree_hash_drift(repo: Path) -> None:
    head = commit(repo, {"a.txt": b"x\n"})
    spec = engine().fixture_spec("skills", repo, head, tracked_file_count=1, tree_sha256="f" * 64)
    with pytest.raises(engine().EligibilityError, match="tree hash"):
        engine().pinned_tree(spec)


def test_refuses_missing_repository(tmp_path: Path) -> None:
    spec = engine().fixture_spec(
        "skills", tmp_path / "absent", "0" * 40, tracked_file_count=1, tree_sha256="0" * 64
    )
    with pytest.raises(engine().EligibilityError):
        engine().pinned_tree(spec)


def test_refuses_unknown_source_id() -> None:
    with pytest.raises(engine().EligibilityError):
        engine().spec("not-a-source")


def test_refuses_duplicate_paths_and_identity_conflicts(repo: Path) -> None:
    head = commit(repo, {"a.txt": b"x\n"})
    entries = engine().pinned_tree(
        engine().fixture_spec("skills", repo, head, tracked_file_count=1, tree_sha256="0" * 64),
        verify_pins=False,
    )
    with pytest.raises(engine().EligibilityError, match="duplicate"):
        engine().records([entries[0], entries[0]], "skills")
    conflicted = [dict(entries[0]), {**entries[0], "path": "b.txt"}]
    document = engine().records(conflicted, "skills")
    assert len({record["sha256"] for record in document}) == 1
    assert engine().content_duplicates(document) == {"sha256_groups": 1, "paths": 2}


# --------------------------------------------------------------- safety overrides


@pytest.mark.parametrize(
    ("path", "data"),
    [
        ("README.md", b""),
        ("skills/x/SKILL.md", b""),
    ],
)
def test_zero_byte_files_are_recorded_but_never_eligible(path: str, data: bytes) -> None:
    status, rule_id = classify("skills", path, data)
    assert status == "exclude"
    assert rule_id == "X_EMPTY"


@pytest.mark.parametrize(
    ("source_id", "path", "rule_id"),
    [
        # Byte-identical binary in an include scope: only the content override excludes it.
        ("rtk", "tests/fixtures/git/latin1_blob.pck", "X_TEXT"),
        # Binary artwork inside a scope that a path rule already excludes: the licensing
        # rule is attributed, because path exclusions precede the safety override.
        ("pm-skills", ".docs/images/pm-skills-install.gif", "X_DOCS_ARTWORK"),
        ("superpowers", "assets/app-icon.png", "X_ARTWORK"),
    ],
)
def test_binary_content_is_excluded_even_inside_include_scopes(
    source_id: str, path: str, rule_id: str
) -> None:
    status, observed = classify(source_id, path, b"\x00\x01binary")
    assert status == "exclude"
    assert observed == rule_id


def test_loc_is_raw_newline_count_not_splitlines(repo: Path) -> None:
    head = commit(
        repo,
        {
            "LICENSE": b"MIT License\n",
            "skills/a.md": b"a\nb\n",
            "skills/b.md": b"a\nb",
            "skills/c.md": b"a\r\nb\r\n",
            "skills/d.md": b"a\rb",
        },
    )
    document = engine().evaluate(
        "skills", repo, head, verify_pin=False, require_license_evidence=False
    )
    assert len(document["files"]) == 5
    records = by_path(document)
    assert records["skills/a.md"]["loc"] == 2
    assert records["skills/b.md"]["loc"] == 1
    assert records["skills/c.md"]["loc"] == 2
    assert records["skills/d.md"]["loc"] == 0
    assert len(b"a\rb".splitlines()) == 2


def test_non_regular_tracked_modes_are_recorded_and_excluded() -> None:
    # skills/AGENTS.md is a tracked symlink whose blob is the 9-byte target text.
    assert engine().classify("skills", "AGENTS.md", b"CLAUDE.md", "120000") == ("exclude", "X_NONREGULAR")
    assert engine().classify("skills", "AGENTS.md", b"CLAUDE.md", "100644") == ("exclude", "D_DEFAULT")
    with pytest.raises(engine().EligibilityError, match="unsupported tracked object mode"):
        engine().classify("skills", "vendor", b"x", "160000")


# ------------------------------------------------------------------ pm-skills rules


def test_pm_skills_docs_tree_is_ruled_out_explicitly() -> None:
    status, rule_id = classify("pm-skills", ".docs/images/plugins.png", b"png")
    assert (status, rule_id) == ("exclude", "X_DOCS_ARTWORK")


def test_pm_skills_plugin_tree_and_root_files_are_eligible() -> None:
    assert classify("pm-skills", "pm-execution/skills/create-prd/SKILL.md", b"x\n") == (
        "eligible_internal_ingestion",
        "R1_SCOPE",
    )
    assert classify("pm-skills", "validate_plugins.py", b"x\n")[1] == "R1_SCOPE"
    assert classify("pm-skills", "tests/test_validator.py", b"x\n")[1] == "R1_SCOPE"
    assert classify("pm-skills", ".github/workflows/tests.yml", b"x\n")[1] == "R1_SCOPE"


def test_pm_skills_apache_derivative_is_excluded_not_folded_into_mit() -> None:
    status, rule_id = classify(
        "pm-skills", "pm-ai-shipping/commands/security-audit-static.md", b"x\n"
    )
    assert (status, rule_id) == ("exclude", "X_THIRD_PARTY_DERIVATIVE")


def test_pm_skills_unknown_top_level_scope_stays_default_excluded() -> None:
    assert classify("pm-skills", "site/index.md", b"x\n") == ("exclude", "D_DEFAULT")


# ------------------------------------------------------------------ skills rules


@pytest.mark.parametrize(
    ("path", "rule_id"),
    [
        ("package-lock.json", "X_LOCKFILE"),
        ("CHANGELOG.md", "X_CHANGELOG_GENERATED"),
        (".changeset/README.md", "X_CHANGESET"),
        (".changeset/teach-quiz-answer-position.md", "X_CHANGESET"),
        ("skills/engineering/pr/SKILL.md", "X_THIRD_PARTY_DERIVATIVE"),
        ("skills/engineering/pr/CREDITS.md", "X_THIRD_PARTY_DERIVATIVE"),
    ],
)
def test_skills_exclusions_fire_on_real_paths(path: str, rule_id: str) -> None:
    status, observed = classify("skills", path, b"x\n")
    assert status == "exclude"
    assert observed == rule_id


def test_skills_authored_scope_is_eligible() -> None:
    for path in (
        "skills/engineering/tdd/SKILL.md",
        "skills/engineering/tdd/agents/openai.yaml",
        "docs/engineering/tdd.md",
        ".agents/adr/0002-ship-as-a-claude-code-plugin.md",
        ".out-of-scope/new-skills.md",
        "scripts/list-skills.sh",
        "SCOPE.md",
        "GLOSSARY.md",
    ):
        assert classify("skills", path, b"x\n") == ("eligible_internal_ingestion", "R1_SCOPE"), path


# -------------------------------------------------------------- superpowers rules


@pytest.mark.parametrize(
    ("path", "rule_id"),
    [
        ("skills/writing-skills/anthropic-best-practices.md", "X_VENDORED_ADAPTATION"),
        ("CODE_OF_CONDUCT.md", "X_SHARE_ALIKE"),
        ("assets/app-icon.png", "X_ARTWORK"),
        ("assets/superpowers-small.svg", "X_ARTWORK"),
        ("tests/brainstorm-server/package-lock.json", "X_LOCKFILE"),
    ],
)
def test_superpowers_exclusions_fire_on_real_paths(path: str, rule_id: str) -> None:
    status, observed = classify("superpowers", path, b"x\n")
    assert status == "exclude"
    assert observed == rule_id


def test_superpowers_skills_tests_and_docs_are_eligible() -> None:
    for path in (
        "skills/brainstorming/scripts/server.cjs",
        "tests/brainstorm-server/server.test.js",
        "docs/superpowers/plans/2026-07-15-sdd-fix-loop-redesign.md",
        ".hermes-plugin/__init__.py",
        ".opencode/plugins/superpowers.js",
        "scripts/bump-version.sh",
        "RELEASE-NOTES.md",
    ):
        assert classify("superpowers", path, b"x\n") == ("eligible_internal_ingestion", "R1_SCOPE"), path


# --------------------------------------------------------------------- rtk rules


@pytest.mark.parametrize(
    "path",
    [
        "engine/src/harness.rs",
        "engine/LICENSE",
        "engine/builtin/default.toml",
        "engine/tests/fixtures/lockfile/Cargo.lock.snap",
    ],
)
def test_rtk_engine_subtree_is_a_separate_bsl_class(path: str) -> None:
    status, rule_id = classify("rtk", path, b"x\n")
    assert (status, rule_id) == ("exclude", "X_BSL_ENGINE")


@pytest.mark.parametrize("path", ["proxy/src/forward.rs", "proxy/LICENSE", "proxy/tests/smoke_binary.rs"])
def test_rtk_proxy_subtree_is_a_separate_bsl_class(path: str) -> None:
    assert classify("rtk", path, b"x\n") == ("exclude", "X_BSL_PROXY")


def test_rtk_plugin_crate_is_bsl_by_manifest_not_apache() -> None:
    assert classify("rtk", "plugin/src/lib.rs", b"x\n") == ("exclude", "X_BSL_PLUGIN")
    assert classify("rtk", "plugin/Cargo.toml", b"x\n") == ("exclude", "X_BSL_PLUGIN")


def test_rtk_layering_never_attributes_bsl_bytes_to_the_apache_class() -> None:
    spec = engine().spec("rtk")
    for rule in spec.rules.rules:
        if rule.decision == "eligible_internal_ingestion":
            for prefix in rule.prefixes:
                assert prefix not in {"engine/", "proxy/", "plugin/"}, (rule.id, prefix)


@pytest.mark.parametrize(
    ("path", "rule_id"),
    [
        ("Cargo.lock", "X_LOCKFILE"),
        ("CHANGELOG.md", "X_CHANGELOG_GENERATED"),
    ],
)
def test_rtk_root_exclusions_fire_on_real_paths(path: str, rule_id: str) -> None:
    assert classify("rtk", path, b"x\n") == ("exclude", rule_id)


@pytest.mark.parametrize(
    "path",
    [
        "src/lib.rs",
        "src/filters/dotnet-build.toml",
        "text/src/lib.rs",
        "tests/fixtures/diff/git_diff_raw.txt",
        "docs/guide/index.md",
        "hooks/rtk-awareness.md",
        "scripts/test-all.sh",
        ".claude/skills/pr-review/SKILL.md",
        "examples/pipelines/opt-in.toml",
        "openclaw/index.ts",
        "Formula/rtk.rb",
        ".rtk/filters.toml",
        "SECURITY.md",
        "DISCLAIMER.md",
    ],
)
def test_rtk_apache_scope_is_eligible(path: str) -> None:
    assert classify("rtk", path, b"x\n") == ("eligible_internal_ingestion", "R1_SCOPE")


# --------------------------------------------------------------- document shape


def test_document_shape_satisfies_the_planner_and_the_zero_byte_defect() -> None:
    document = engine().build_document(
        engine().spec("skills"),
        [
            {"path": "LICENSE", "git_mode": "100644", "git_blob": "2" * 40, "data": b"MIT License\n"},
            {"path": "skills/a/SKILL.md", "git_mode": "100644", "git_blob": "0" * 40, "data": b"a\nb\n"},
            {"path": "empty/__init__.py", "git_mode": "100644", "git_blob": "1" * 40, "data": b""},
        ],
        head="0" * 40,
        tracked_path_listing_sha256="0" * 64,
        require_license_evidence=False,
    )
    assert document["counts"] == {"eligible_internal_ingestion": 2, "exclude": 1}
    assert document["loc_by_classification"]["eligible_internal_ingestion"] == 3
    records = document["files"]
    assert {record["path"] for record in records} == {"LICENSE", "skills/a/SKILL.md", "empty/__init__.py"}
    for record in records:
        assert set(record) >= {"source_id", "path", "sha256", "bytes", "loc", "status", "rule_id"}
        assert record["status"] == record["classification"]
        assert 0 <= record["loc"] <= record["bytes"]
        assert len(record["sha256"]) == 64
    empty = by_path(document)["empty/__init__.py"]
    assert (empty["bytes"], empty["loc"], empty["status"]) == (0, 0, "exclude")
    eligible = [
        {key: record[key] for key in ("source_id", "path", "sha256", "bytes", "loc")}
        for record in records
        if record["status"] == "eligible_internal_ingestion"
    ]
    plan = planner().plan_fair_share(
        eligible, {"L1": {"file_count": 2, "loc": 2, "bytes": 15}}
    )
    assert plan["levels"]["L1"]["status"] == "PLANNED"
    assert [entry["path"] for entry in plan["levels"]["L1"]["files"]] == ["LICENSE", "skills/a/SKILL.md"]


def test_every_rule_id_used_is_declared_with_a_decision() -> None:
    for source_id, spec in engine().SOURCES.items():
        rules = spec.rules
        assert rules.rule_ids == tuple(rule.id for rule in rules.rules), source_id
        for rule in rules.rules:
            assert rule.decision in {"eligible_internal_ingestion", "exclude"}, (source_id, rule.id)
            assert rule.reason.strip(), (source_id, rule.id)
        assert set(rules.decisions) == set(rules.rule_ids)


def test_license_evidence_lists_paths_that_exist_in_the_source() -> None:
    for source_id, spec in engine().SOURCES.items():
        assert spec.license_evidence, source_id
        for evidence in spec.license_evidence:
            assert evidence.path and evidence.license_id, source_id
        if source_id == "rtk":
            paths = {evidence.path for evidence in spec.license_evidence}
            assert {"LICENSE", "engine/LICENSE", "proxy/LICENSE"} <= paths


def test_bsl_decision_is_quoted_and_never_presented_as_apache() -> None:
    document = engine().license_class_notes("rtk")
    bsl = document["classes"]["bsl_nonproduction"]
    assert "non-production use" in bsl["grant_quote"]
    assert bsl["decision"] == "exclude"
    assert "Apache-2.0" not in bsl["decision"]
    assert document["classes"]["apache_2_0"]["decision"] == "eligible_internal_ingestion"
    assert "Change Date" in bsl["grant_quote"] or "2030-09-09" in json.dumps(bsl)


# --------------------------------------------------------------------- real pins


REAL = Path("/root/src")


@pytest.mark.parametrize(
    ("source_id", "tracked", "eligible", "excluded", "eligible_bytes", "eligible_loc"),
    [
        ("pm-skills", 161, 155, 6, 625550, 13837),
        ("rtk", 798, 672, 126, 7750027, 212394),
        ("skills", 190, 167, 23, 620763, 8133),
        ("superpowers", 238, 231, 7, 1941162, 47750),
    ],
)
def test_real_pinned_source_reproduces_recorded_counts(
    source_id: str, tracked: int, eligible: int, excluded: int, eligible_bytes: int, eligible_loc: int
) -> None:
    spec = engine().spec(source_id)
    if not (spec.repo / ".git").exists():
        pytest.skip(f"pinned source absent: {spec.repo}")
    document = engine().evaluate(source_id)
    assert document["head"] == spec.pinned_commit
    assert document["tracked_file_count"] == tracked
    assert len(document["files"]) == tracked
    assert document["counts"]["eligible_internal_ingestion"] == eligible
    assert document["counts"]["exclude"] == excluded
    assert document["bytes_by_classification"]["eligible_internal_ingestion"] == eligible_bytes
    assert document["loc_by_classification"]["eligible_internal_ingestion"] == eligible_loc
    assert sum(document["counts_by_rule"].values()) == tracked
    assert all(record["bytes"] > 0 for record in document["files"] if record["status"] != "exclude")
    paths = [record["path"] for record in document["files"]]
    assert paths == sorted(paths, key=lambda path: path.encode("utf-8"))
    assert len(paths) == len(set(paths))


@pytest.mark.skipif(not REAL.is_dir(), reason="pinned sources are absent")
def test_real_pool_from_all_four_sources_plans_without_zero_byte_or_loc_violations() -> None:
    pool = []
    for source_id in engine().SOURCES:
        if not (engine().spec(source_id).repo / ".git").exists():
            pytest.skip("pinned source absent")
        document = engine().evaluate(source_id)
        pool += [
            {key: record[key] for key in ("source_id", "path", "sha256", "bytes", "loc")}
            for record in document["files"]
            if record["status"] == "eligible_internal_ingestion"
        ]
    plan = planner().plan_fair_share(pool, {"L1": {"file_count": 100, "loc": 0, "bytes": 0}})
    assert plan["pool"]["file_count"] == len(pool)
    assert sorted(plan["pool"]["sources"]) == ["pm-skills", "rtk", "skills", "superpowers"]
    assert plan["levels"]["L1"]["status"] == "PLANNED"
    assert plan["levels"]["L1"]["degenerate_single_source"] is False


ARTIFACTS = Path(__file__).resolve().parents[2] / ".superpowers/finish-loop/wave5"


@pytest.mark.parametrize("source_id", ["pm-skills", "rtk", "skills", "superpowers"])
def test_committed_artifact_matches_a_fresh_evaluation(source_id: str) -> None:
    path = ARTIFACTS / f"{source_id}-eligibility.json"
    spec = engine().spec(source_id)
    if not path.exists() or not (spec.repo / ".git").exists():
        pytest.skip("artifact or pinned source absent")
    recorded = json.loads(path.read_text(encoding="utf-8"))
    fresh = engine().evaluate(source_id)
    assert recorded["head"] == fresh["head"] == spec.pinned_commit
    assert recorded["tracked_file_count"] == fresh["tracked_file_count"] == spec.tracked_file_count
    assert recorded["tracked_path_listing_sha256"] == fresh["tracked_path_listing_sha256"]
    assert recorded["counts"] == fresh["counts"]
    assert recorded["files"] == fresh["files"]
    # The artifact as written on disk must satisfy the unmodified planner loader.
    records, provenance = planner()._load_pool_records(path, "eligible_internal_ingestion")
    assert provenance["records_in_document"] == spec.tracked_file_count
    assert provenance["records_used"] == fresh["counts"]["eligible_internal_ingestion"]
    assert provenance["records_excluded_zero_byte"] == []
    assert all(record["source_id"] == source_id for record in records)
    assert recorded["artifact_use"].startswith("Internal ingestion eligibility")
    assert recorded["admitted"] is False and recorded["materialized"] is False


# ------------------------------------------------------------------------- CLI


def test_cli_writes_the_artifact_and_refuses_bad_pins(repo: Path, tmp_path: Path) -> None:
    module = engine()
    files = {"LICENSE": b"MIT License\n", "package.json": b"{}\n", "skills/a.md": b"a\n"}
    head = commit(repo, files)
    tree = module.tree_sha256(
        module.pinned_tree(
            module.fixture_spec("skills", repo, head, tracked_file_count=3, tree_sha256="0" * 64),
            verify_pins=False,
        )
    )
    spec = module.fixture_spec("skills", repo, head, tracked_file_count=3, tree_sha256=tree)
    destination = tmp_path / "skills-eligibility.json"
    assert module.write_source_document(spec, destination) == 0
    document = json.loads(destination.read_text(encoding="utf-8"))
    assert document["schema"] == "four-source-path-eligibility-per-file/v1"
    assert document["source_id"] == "skills"
    assert document["head"] == head
    assert document["tracked_path_listing_sha256"]
    assert document["artifact_use"].startswith("Internal ingestion eligibility")
    assert {item["path"] for item in document["license_evidence"]} == {"LICENSE", "package.json"}
    broken = module.fixture_spec("skills", repo, head, tracked_file_count=3, tree_sha256="f" * 64)
    assert module.write_source_document(broken, destination) == 2


def test_cli_main_rejects_an_unknown_source_id(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    module = engine()
    assert module.main(["--source-id", "nope", "--out-dir", str(tmp_path)]) == 2
    assert "unknown source" in capsys.readouterr().err
