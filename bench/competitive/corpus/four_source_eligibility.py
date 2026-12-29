"""Per-file internal-ingestion eligibility for four pinned corpus sources.

This module extends the wave-1 Headroom pattern (``headroom_eligibility.py``) to
the four sources that were pinned in ``canonical-inventory.json`` but never
reviewed for eligibility: ``pm-skills``, ``rtk``, ``skills`` and ``superpowers``.
One generic engine handles all four; each source supplies its own ordered rule
set and licence evidence.

What a record means
-------------------
Every tracked path at the pinned commit gets exactly one record: source id,
repository-relative path, ``sha256`` of the committed blob, ``bytes``, ``loc``,
``status`` and the ``rule_id`` that decided it. Excluded rows stay in the
artifact so a reviewer can audit the whole tree instead of only the survivors,
and a zero-byte row can never be mistaken for ingestible input because it is
always ``exclude`` with rule ``X_EMPTY``.

``loc`` is ``blob.count(b"\\n")`` on the committed blob: a raw newline count, not
``splitlines()``, not a language-aware LOC and independent of decodability. The
planner's invariant ``0 <= loc <= bytes`` therefore holds by construction.

Honesty boundaries
------------------
* Eligibility metadata only. Nothing is copied, admitted, materialized or
  benchmarked; no product is run, and disk bytes are never assumed to match
  these hashes. A separate independent check owns byte-level verification.
* Only committed blobs of the pinned commit are read (``git cat-file --batch``),
  never the worktree. A HEAD other than the pin, a dirty worktree, a tracked
  count or tree-hash mismatch, or an unreadable blob refuses before any record
  is produced, so a record can never describe uncommitted local content.
* Path-scoped classification, not legal advice and not an approval. The licence
  text actually read is hashed into ``license_evidence``; obligations and open
  questions are stated in the report, not resolved here.
* Whole-file granularity, path-based matching. A file that adapts third-party
  prose is excluded by an explicit path rule; prose *mentions* of other licences
  never relicense or exclude a repository-authored file by themselves.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCHEMA = "four-source-path-eligibility-per-file/v1"
ARTIFACT_KIND = "internal_ingestion_eligibility_per_file"
ARTIFACT_USE = (
    "Internal ingestion eligibility, not legal approval. These are path-scoped internal-use "
    "classifications under the existing user authorization; they are not a redistribution "
    "permission, a legal opinion, or an admission of any file into a corpus."
)

ELIGIBLE = "eligible_internal_ingestion"
EXCLUDE = "exclude"

DECISIONS: frozenset[str] = frozenset({ELIGIBLE, EXCLUDE})

#: Tracked object modes the engine accepts. ``120000`` is a Git symlink, whose
#: blob is the link target text: it is recorded and always excluded because the
#: corpus ingests whole regular files. Submodules (``160000``) are refused.
REGULAR_MODES: frozenset[str] = frozenset({"100644", "100755"})
ACCEPTED_MODES: frozenset[str] = REGULAR_MODES | {"120000"}

DEFAULT_RULE_ID = "D_DEFAULT"
NONREGULAR_RULE_ID = "X_NONREGULAR"
EMPTY_RULE_ID = "X_EMPTY"
TEXT_RULE_ID = "X_TEXT"

#: Rules with no path matcher: they are applied by the engine, never by matching.
SAFETY_RULE_IDS: frozenset[str] = frozenset({NONREGULAR_RULE_ID, EMPTY_RULE_ID, TEXT_RULE_ID})

LIMITATIONS: tuple[str, ...] = (
    "Eligibility metadata only: this artifact does not verify that bytes on disk match the "
    "recorded sha256/bytes/loc values. A separate independent verification check owns that.",
    "Internal ingestion eligibility, not legal approval: no licence question raised here is "
    "settled, and no human signature is invented.",
    "Whole-file granularity and path-based matching: a rule that names a file excludes all of it, "
    "and prose mentions of another licence do not by themselves reclassify a file.",
    "loc is a raw newline count for every record, by design of the corpus allocator. For excluded "
    "non-text files that number is a byte-stream newline count, not a text line count.",
    "Excluded scopes are listed explicitly in the report with their byte mass, so a later reviewer "
    "widening a rule sees the blast radius instead of re-deriving it.",
    "Any later redistribution, sublicensing or hosted use needs a separate compliance review; "
    "nothing here grants it, and BSL-1.1 subtrees are excluded precisely because of that gap.",
)


class EligibilityError(ValueError):
    """Raised when a pinned source or a rule set cannot be honoured honestly."""


# --------------------------------------------------------------------------- rules


@dataclass(frozen=True)
class Rule:
    """One ordered path rule.

    ``prefixes`` match whole path prefixes, ``exact_paths`` match exactly, and
    ``path_components`` match a directory component at any depth (so a file
    named ``vendor.rs`` is not mistaken for a vendored directory).
    """

    id: str
    decision: str
    reason: str
    prefixes: tuple[str, ...] = ()
    exact_paths: tuple[str, ...] = ()
    path_components: tuple[str, ...] = ()
    suffixes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.decision not in DECISIONS:
            raise EligibilityError(f"rule {self.id} has an invalid decision {self.decision!r}")
        if not self.reason.strip():
            raise EligibilityError(f"rule {self.id} carries no reason")
        if self.id in SAFETY_RULE_IDS or self.id == DEFAULT_RULE_ID:
            return
        if not (self.prefixes or self.exact_paths or self.path_components or self.suffixes):
            raise EligibilityError(f"rule {self.id} matches nothing")

    def matches(self, path: str) -> bool:
        if path in self.exact_paths:
            return True
        if self.prefixes and path.startswith(self.prefixes):
            return True
        if self.suffixes and path.endswith(self.suffixes):
            return True
        if self.path_components:
            directories = path.split("/")[:-1]
            return any(component in self.path_components for component in directories)
        return False


@dataclass(frozen=True)
class RuleSet:
    """Ordered rules plus the safety overrides every source shares."""

    rules: tuple[Rule, ...]

    def __post_init__(self) -> None:
        ids = [rule.id for rule in self.rules]
        if len(ids) != len(set(ids)):
            raise EligibilityError("duplicate rule id in rule set")
        for safety in (NONREGULAR_RULE_ID, EMPTY_RULE_ID, TEXT_RULE_ID):
            if safety not in ids:
                raise EligibilityError(f"rule set omits the shared safety rule {safety}")
        if not any(rule.decision == ELIGIBLE for rule in self.rules):
            raise EligibilityError("rule set has no include rule")

    @property
    def rule_ids(self) -> tuple[str, ...]:
        return tuple(rule.id for rule in self.rules)

    @property
    def decisions(self) -> dict[str, str]:
        return {rule.id: rule.decision for rule in self.rules}

    def rule(self, rule_id: str) -> Rule:
        for rule in self.rules:
            if rule.id == rule_id:
                return rule
        raise EligibilityError(f"unknown rule id: {rule_id}")

    def match(self, path: str) -> Rule | None:
        """Return the first matching rule: excludes are ordered before includes."""
        for rule in self.rules:
            if rule.id in SAFETY_RULE_IDS or rule.id == DEFAULT_RULE_ID:
                continue
            if rule.matches(path):
                return rule
        return None


def _safety_rules() -> tuple[Rule, ...]:
    return (
        Rule(
            id=NONREGULAR_RULE_ID,
            decision=EXCLUDE,
            reason=(
                "Safety override: the tracked object is a symlink (and submodules are refused "
                "outright), so there is no regular whole file to ingest."
            ),
        ),
        Rule(
            id=EMPTY_RULE_ID,
            decision=EXCLUDE,
            reason=(
                "Safety override: zero-byte files are recorded but never eligible, because the "
                "corpus planner rejects bytes<=0 and wave-1 wrongly carried 3 such records as eligible."
            ),
        ),
        Rule(
            id=TEXT_RULE_ID,
            decision=EXCLUDE,
            reason=(
                "Safety override: only UTF-8-decodable, NUL-free text can be ingested; binary or "
                "undecodable content is excluded whatever its path scope."
            ),
        ),
        Rule(
            id=DEFAULT_RULE_ID,
            decision=EXCLUDE,
            reason=(
                "Default decision: no reviewed include rule matches this path, so it stays excluded "
                "until a rule change is reviewed rather than being admitted by omission."
            ),
        ),
    )


# ------------------------------------------------------------------- source specs


@dataclass(frozen=True)
class LicenseEvidence:
    """A tracked licence/notice path whose committed blob is hashed into the artifact."""

    path: str
    license_id: str
    scope: str


@dataclass(frozen=True)
class SourceSpec:
    source_id: str
    repo: Path
    pinned_commit: str
    tracked_file_count: int
    tree_sha256: str
    rules: RuleSet
    license_evidence: tuple[LicenseEvidence, ...]
    license_summary: str
    rule_source: str = "bench/competitive/corpus/four_source_eligibility.py"

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[0-9a-f]{40}", self.pinned_commit):
            raise EligibilityError(f"invalid commit pin for {self.source_id}: {self.pinned_commit!r}")
        if not re.fullmatch(r"[0-9a-f]{64}", self.tree_sha256):
            raise EligibilityError(f"invalid tree hash for {self.source_id}: {self.tree_sha256!r}")
        if self.tracked_file_count <= 0:
            raise EligibilityError(f"tracked_file_count must be positive for {self.source_id}")
        if not self.license_evidence:
            raise EligibilityError(f"{self.source_id} names no licence evidence")


#: Root files retained as repository-authored configuration/project material. The
#: licence texts are listed as evidence *and* kept eligible, because the corpus
#: must be able to carry the notice with any materialized copy.
_PM_SKILLS_ROOT: tuple[str, ...] = (
    ".gitattributes",
    ".gitignore",
    "AGENTS.md",
    "CHANGELOG.md",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "README.md",
    "validate_plugins.py",
)

_SKILLS_ROOT: tuple[str, ...] = (
    ".gitignore",
    "CLAUDE.md",
    "GLOSSARY.md",
    "LICENSE",
    "README.md",
    "SCOPE.md",
    "package.json",
)

_SUPERPOWERS_ROOT: tuple[str, ...] = (
    ".gitattributes",
    ".gitignore",
    ".pre-commit-config.yaml",
    ".version-bump.json",
    "AGENTS.md",
    "GEMINI.md",
    "LICENSE",
    "README.md",
    "RELEASE-NOTES.md",
    "gemini-extension.json",
    "index.js",
    "package.json",
)

_RTK_ROOT: tuple[str, ...] = (
    ".git-blame-ignore-revs",
    ".gitattributes",
    ".gitignore",
    ".semgrep.yml",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    "Cargo.toml",
    "DISCLAIMER.md",
    "INSTALL.md",
    "LICENSE",
    "README.md",
    "README_es.md",
    "README_fr.md",
    "README_ja.md",
    "README_ko.md",
    "README_pt.md",
    "README_zh.md",
    "SECURITY.md",
    "build.rs",
    "install.sh",
    "release-please-config.json",
    "rustfmt.toml",
)

_RTK_INCLUDE_PREFIXES: tuple[str, ...] = (
    ".cargo/",
    ".claude/",
    ".github/",
    ".rtk/",
    "Formula/",
    "docs/",
    "examples/",
    "hooks/",
    "openclaw/",
    "scripts/",
    "src/",
    "tests/",
    "text/",
)

_LOCK_BASENAMES: tuple[str, ...] = ("Cargo.lock", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "uv.lock")


def _lockfile_rule() -> Rule:
    return Rule(
        id="X_LOCKFILE",
        decision=EXCLUDE,
        reason=(
            "Dependency-resolution output, not a grant and not repository-authored content: a "
            "lockfile records third-party versions and hashes and would smuggle dependency "
            "metadata into the corpus as if it were source."
        ),
        suffixes=_LOCK_BASENAMES,
    )


def _pm_skills_rules() -> RuleSet:
    return RuleSet(
        rules=(
            Rule(
                id="X_DOCS_ARTWORK",
                decision=EXCLUDE,
                reason=(
                    "`.docs/` is 5,659,530 bytes of 6,298,622 (89.9%): five screenshot/install "
                    "images (PNG/WebP/GIF). Unreviewed binary artwork mass of unknown provenance is "
                    "ruled out explicitly instead of being carried in by a broad include."
                ),
                prefixes=(".docs/",),
            ),
            Rule(
                id="X_THIRD_PARTY_DERIVATIVE",
                decision=EXCLUDE,
                reason=(
                    "The file states its method is 'adapted from the public, Apache-2.0 "
                    "security-guidance plugin in Anthropic's claude-plugins-official repository'. "
                    "It is a third-party derivative, so the repo-wide MIT notice does not cover it "
                    "and it is excluded rather than folded into the MIT class."
                ),
                exact_paths=("pm-ai-shipping/commands/security-audit-static.md",),
            ),
            Rule(
                id="R1_SCOPE",
                decision=ELIGIBLE,
                reason=(
                    "Repository-authored tracked material under the root MIT licence: the plugin "
                    "trees (skills/commands/references/manifests), repo tests, CI config, editor "
                    "plugin manifests and the named root project files. CHANGELOG.md is included "
                    "because .github/workflows/tag-on-merge.yml only reads it to cut tags; it is "
                    "hand-authored, not generated."
                ),
                prefixes=(
                    ".claude-plugin/",
                    ".cursor-plugin/",
                    ".github/",
                    "pm-ai-shipping/",
                    "pm-data-analytics/",
                    "pm-execution/",
                    "pm-go-to-market/",
                    "pm-market-research/",
                    "pm-marketing-growth/",
                    "pm-product-discovery/",
                    "pm-product-strategy/",
                    "pm-toolkit/",
                    "tests/",
                ),
                exact_paths=_PM_SKILLS_ROOT,
            ),
        )
        + _safety_rules()
    )


def _skills_rules() -> RuleSet:
    return RuleSet(
        rules=(
            Rule(
                id="X_CHANGELOG_GENERATED",
                decision=EXCLUDE,
                reason=(
                    "Release-generated: .github/workflows/release.yml runs `npm run version`, i.e. "
                    "`changeset version`, which rewrites CHANGELOG.md from the .changeset fragments. "
                    "Generated release text is not repository-authored source."
                ),
                exact_paths=("CHANGELOG.md",),
            ),
            Rule(
                id="X_CHANGESET",
                decision=EXCLUDE,
                reason=(
                    "`.changeset/` holds release-please/changesets release-note fragments plus their "
                    "config; they are consumed and deleted by `changeset version`, so they are "
                    "release bookkeeping, not source, and are excluded as instructed by the review scope."
                ),
                prefixes=(".changeset/",),
            ),
            Rule(
                id="X_THIRD_PARTY_DERIVATIVE",
                decision=EXCLUDE,
                reason=(
                    "skills/engineering/pr/CREDITS.md says the Summary section comes from Dex Horthy's "
                    "`show-me` skill, 'reproduced almost word for word', and SKILL.md frontmatter "
                    "carries the same credit. The upstream skill's licence is not established in this "
                    "tree, so both files are excluded instead of inheriting the repo MIT."
                ),
                exact_paths=("skills/engineering/pr/SKILL.md", "skills/engineering/pr/CREDITS.md"),
            ),
            _lockfile_rule(),
            Rule(
                id="R1_SCOPE",
                decision=ELIGIBLE,
                reason=(
                    "Repository-authored tracked material under the root MIT licence: skill trees "
                    "(SKILL.md, references, agents/openai.yaml, scripts and templates), the docs/ "
                    "prose, .agents/ ADRs and working notes, .out-of-scope/ proposals, scripts/, CI "
                    "config, plugin manifests and the named root project files."
                ),
                prefixes=(
                    ".agents/",
                    ".claude-plugin/",
                    ".github/",
                    ".out-of-scope/",
                    "docs/",
                    "scripts/",
                    "skills/",
                ),
                exact_paths=_SKILLS_ROOT,
            ),
        )
        + _safety_rules()
    )


def _superpowers_rules() -> RuleSet:
    return RuleSet(
        rules=(
            Rule(
                id="X_VENDORED_ADAPTATION",
                decision=EXCLUDE,
                reason=(
                    "Vendored third-party document: RELEASE-NOTES.md calls it the 'Official Anthropic "
                    "skill authoring guide' and docs/superpowers/specs/2026-05-05-platform-neutral-"
                    "prose-design.md calls it 'a vendored adaptation of an external doc'. No licence "
                    "grant for that upstream text is tracked here, so it is excluded."
                ),
                exact_paths=("skills/writing-skills/anthropic-best-practices.md",),
            ),
            Rule(
                id="X_SHARE_ALIKE",
                decision=EXCLUDE,
                reason=(
                    "CODE_OF_CONDUCT.md states it is adapted from Contributor Covenant v3.0, which is "
                    "CC BY-SA 4.0. Share-alike text outside the repo MIT is a different licence class; "
                    "excluded so the MIT class stays homogeneous rather than absorbing SA obligations."
                ),
                exact_paths=("CODE_OF_CONDUCT.md",),
            ),
            Rule(
                id="X_ARTWORK",
                decision=EXCLUDE,
                reason=(
                    "Brand artwork (two PNG logos and one SVG mark) with trademark/design provenance "
                    "that is not established by the tracked MIT text; excluded as non-source artwork."
                ),
                prefixes=("assets/",),
            ),
            _lockfile_rule(),
            Rule(
                id="R1_SCOPE",
                decision=ELIGIBLE,
                reason=(
                    "Repository-authored tracked material under the root MIT licence: skill trees, "
                    "the shell/JS/Python test suites, docs and dated plans/specs, hook and packaging "
                    "scripts, per-harness plugin manifests and the named root project files. "
                    "RELEASE-NOTES.md is included because it is maintained by hand (the repo's own "
                    "plan says 'annotate, don't rewrite') and no workflow regenerates it."
                ),
                prefixes=(
                    ".agents/",
                    ".antigravity-plugin/",
                    ".claude-plugin/",
                    ".codex-plugin/",
                    ".cursor-plugin/",
                    ".devin-plugin/",
                    ".github/",
                    ".hermes-plugin/",
                    ".kimi-plugin/",
                    ".muse-plugin/",
                    ".opencode/",
                    ".pi/",
                    "docs/",
                    "hooks/",
                    "scripts/",
                    "skills/",
                    "tests/",
                ),
                exact_paths=_SUPERPOWERS_ROOT,
            ),
        )
        + _safety_rules()
    )


def _rtk_rules() -> RuleSet:
    return RuleSet(
        rules=(
            Rule(
                id="X_BSL_ENGINE",
                decision=EXCLUDE,
                reason=(
                    "Business Source License 1.1 subtree, not Apache-2.0: engine/LICENSE names "
                    "Licensor RTK AI Labs, the Licensed Work 'rtk-engine', Change Date 2030-09-09 and "
                    "Change License Apache-2.0, and engine/Cargo.toml declares license = BUSL-1.1. "
                    "Kept as its own narrower class (see license_classes) instead of being folded "
                    "into the root Apache-2.0 include."
                ),
                prefixes=("engine/",),
            ),
            Rule(
                id="X_BSL_PROXY",
                decision=EXCLUDE,
                reason=(
                    "Business Source License 1.1 subtree: proxy/LICENSE names the Licensed Work "
                    "'rtk-proxy' with the same Change Date and proxy/Cargo.toml declares "
                    "license = BUSL-1.1. Separate class, never an Apache-2.0 include."
                ),
                prefixes=("proxy/",),
            ),
            Rule(
                id="X_BSL_PLUGIN",
                decision=EXCLUDE,
                reason=(
                    "plugin/Cargo.toml declares license = BUSL-1.1 (rtk-plugin depends on rtk-engine), "
                    "so this third crate in the root workspace is BSL too even though no LICENSE file "
                    "sits inside it. Found by reading every Cargo.toml, not by path convention."
                ),
                prefixes=("plugin/",),
            ),
            Rule(
                id="X_CHANGELOG_GENERATED",
                decision=EXCLUDE,
                reason=(
                    "Release-generated, on the repository's own testimony: .claude/agents/rust-rtk.md "
                    "says 'CHANGELOG.md is auto-generated by release-please - do not edit manually' and "
                    "src/cmds/README.md repeats it, with release-please-config.json and "
                    ".release-please-manifest.json tracked at the root. Generated release bookkeeping "
                    "is not repository-authored source."
                ),
                exact_paths=("CHANGELOG.md", ".release-please-manifest.json"),
            ),
            _lockfile_rule(),
            Rule(
                id="R1_SCOPE",
                decision=ELIGIBLE,
                reason=(
                    "Repository-authored tracked material under the root Apache-2.0 licence (the "
                    "`rtk` CLI crate, `text` crate, tests and fixtures, docs, hooks, scripts, agent "
                    "configs, examples, packaging formula), excluding the BSL subtrees above. No "
                    "vendored third-party source tree was found: every SPDX/copyright hit is the "
                    "engine/proxy licence texts, one filter fixture quoting Microsoft output, or a "
                    "generated marker in repository-authored code."
                ),
                prefixes=_RTK_INCLUDE_PREFIXES,
                exact_paths=_RTK_ROOT,
            ),
        )
        + _safety_rules()
    )


_BSL_GRANT_QUOTE = (
    "The Licensor hereby grants you the right to copy, modify, create derivative works, "
    "redistribute, and make non-production use of the Licensed Work. The Licensor may make an "
    "Additional Use Grant, above, permitting limited production use."
)
_BSL_ADDITIONAL_USE_ENGINE = (
    "You may use the Licensed Work in production, without charge, including as a component of the "
    "`rtk` command-line binary and the `rtk-proxy` daemon distributed by RTK AI Labs. This grant "
    "does not permit offering the Licensed Work, or a derivative of it, to third parties as a paid "
    "or hosted product or service; for that, contact contact@rtk-ai.app."
)


def _mit_evidence(holder: str) -> tuple[LicenseEvidence, ...]:
    return (
        LicenseEvidence(
            path="LICENSE",
            license_id="MIT",
            scope=f"Repository-wide MIT grant, {holder}; covers repository-authored tracked files only.",
        ),
    )


SOURCES: dict[str, SourceSpec] = {
    "pm-skills": SourceSpec(
        source_id="pm-skills",
        repo=Path("/root/src/pm-skills"),
        pinned_commit="07b34f64ee828df08953f505b7f747aef85ae7c6",
        tracked_file_count=161,
        tree_sha256="37fbe6a52bc92c9f2bb76cdafcde23a66d009a8b40b938ac042c0ced8c73247f",
        rules=_pm_skills_rules(),
        license_evidence=_mit_evidence("Copyright (c) 2026 Pawel Huryn"),
        license_summary=(
            "Root LICENSE is MIT (Pawel Huryn, 2026) and README repeats 'MIT — see LICENSE'. "
            "The Apache-2.0-derived command file and the .docs/ image mass are carved out "
            "explicitly; nothing else in the tree claims a different licence."
        ),
    ),
    "rtk": SourceSpec(
        source_id="rtk",
        repo=Path("/root/src/rtk"),
        pinned_commit="f16becacd2f40616839333b3e0e281e40a0bc823",
        tracked_file_count=798,
        tree_sha256="e9bc5cf7ac94840bb03acbff6fc4182ec26925d93dc719f8132e0c2a3b9da084",
        rules=_rtk_rules(),
        license_evidence=(
            LicenseEvidence(
                path="LICENSE",
                license_id="Apache-2.0",
                scope="Root licence: the `rtk` CLI crate, `text` crate, tests, docs, hooks and scripts.",
            ),
            LicenseEvidence(
                path="engine/LICENSE",
                license_id="BUSL-1.1",
                scope=(
                    "Business Source License 1.1 for `rtk-engine`: copy/modify/derive/redistribute "
                    "and non-production use; production only via the Additional Use Grant inside the "
                    "rtk binary; converts to Apache-2.0 on 2030-09-09."
                ),
            ),
            LicenseEvidence(
                path="proxy/LICENSE",
                license_id="BUSL-1.1",
                scope=(
                    "Business Source License 1.1 for `rtk-proxy`: same non-production grant; the "
                    "Additional Use Grant covers only use alongside the rtk binary, never a paid or "
                    "hosted offering to third parties."
                ),
            ),
            LicenseEvidence(
                path="plugin/Cargo.toml",
                license_id="BUSL-1.1",
                scope="SPDX declaration `license = \"BUSL-1.1\"` for the rtk-plugin crate; no nested LICENSE file.",
            ),
            LicenseEvidence(
                path="Formula/rtk.rb",
                license_id="Apache-2.0 AND BUSL-1.1",
                scope="Homebrew formula declares `license all_of: [\"Apache-2.0\", \"BUSL-1.1\"]`, matching the split.",
            ),
            LicenseEvidence(
                path="DISCLAIMER.md",
                license_id="Apache-2.0 AND BUSL-1.1",
                scope="Repository disclaimer restates the Apache-2.0 CLI / BUSL-1.1 engine-and-proxy split.",
            ),
        ),
        license_summary=(
            "Apache-2.0 covers the root tree and the `rtk`/`rtk-text` crates, but two subtrees "
            "(engine/, proxy/) and one crate (plugin/) are Business Source License 1.1 — source-"
            "available, not OSI-open-source. The BSL text grants copying, modification, derivative "
            "works and redistribution for NON-PRODUCTION use, plus a narrow Additional Use Grant "
            "permitting production use inside RTK's own binaries; it forbids offering the work or a "
            "derivative to third parties as a paid or hosted product, and it converts to Apache-2.0 "
            "on 2030-09-09. Those subtrees are therefore a separate, narrower class that is excluded "
            "from the Apache-2.0 include rather than merged into it."
        ),
    ),
    "skills": SourceSpec(
        source_id="skills",
        repo=Path("/root/src/skills"),
        pinned_commit="49dd158d1076134a641b33efb035946536778336",
        tracked_file_count=190,
        tree_sha256="459b8bc8586552eae5b3a35be36d8d5f80be06ef805fc1a297f012916574af11",
        rules=_skills_rules(),
        license_evidence=(
            *_mit_evidence("Copyright (c) 2026 Matt Pocock"),
            LicenseEvidence(
                path="package.json",
                license_id="MIT",
                scope="`\"license\": \"MIT\"` in the package manifest, consistent with LICENSE.",
            ),
        ),
        license_summary=(
            "Root LICENSE is MIT (Matt Pocock, 2026) and package.json declares MIT. Excluded: the "
            "changesets-generated CHANGELOG and .changeset fragments, the lockfile, and the two "
            "`pr` files that reproduce an unlicensed third-party skill almost word for word."
        ),
    ),
    "superpowers": SourceSpec(
        source_id="superpowers",
        repo=Path("/root/src/superpowers"),
        pinned_commit="bb92a77741419a4ab5f06e711a283343f1ada0c3",
        tracked_file_count=238,
        tree_sha256="51ba2f3624dc2b71f31bbc58104daf2d413d3faf43dde9eaae7fd096fbf3e6b8",
        rules=_superpowers_rules(),
        license_evidence=(
            *_mit_evidence("Copyright (c) 2025 Jesse Vincent"),
            LicenseEvidence(
                path="package.json",
                license_id="MIT",
                scope="package manifest for the repo's own tooling; LICENSE remains the governing text.",
            ),
        ),
        license_summary=(
            "Root LICENSE is MIT (Jesse Vincent, 2025). Three files sit outside that grant and are "
            "excluded: the vendored Anthropic best-practices doc, the CC BY-SA Contributor Covenant "
            "code of conduct, and brand artwork. RELEASE-NOTES.md is hand-maintained and stays in."
        ),
    ),
}


def spec(source_id: str) -> SourceSpec:
    """Return the reviewed spec for ``source_id`` or refuse."""
    if not isinstance(source_id, str) or source_id not in SOURCES:
        raise EligibilityError(f"unknown source id: {source_id!r}")
    return SOURCES[source_id]


def fixture_spec(
    source_id: str,
    repo: str | os.PathLike[str],
    pinned_commit: str,
    *,
    tracked_file_count: int,
    tree_sha256: str,
) -> SourceSpec:
    """Build a spec that keeps a real source's rule set but retargets a test repository."""
    base = spec(source_id)
    return SourceSpec(
        source_id=base.source_id,
        repo=Path(repo).resolve(),
        pinned_commit=pinned_commit,
        tracked_file_count=tracked_file_count,
        tree_sha256=tree_sha256,
        rules=base.rules,
        license_evidence=base.license_evidence,
        license_summary=base.license_summary,
        rule_source=base.rule_source,
    )


def license_class_notes(source_id: str) -> dict[str, Any]:
    """Return the licence-class table for a source, with rtk's BSL split spelled out.

    The BSL entry quotes the grant verbatim and states what it does and does not
    allow, so no reader can mistake the class for Apache-2.0.
    """
    spec(source_id)
    if source_id != "rtk":
        return {
            "source_id": source_id,
            "classes": {
                "repo_mit": {
                    "decision": ELIGIBLE,
                    "licence": "MIT",
                    "covers": "repository-authored tracked files only, with the carve-outs above",
                    "obligation": "carry the MIT notice and copyright with any copy or substantial portion",
                }
            },
        }
    return {
        "source_id": "rtk",
        "classes": {
            "apache_2_0": {
                "decision": ELIGIBLE,
                "licence": "Apache-2.0",
                "covers": "root tree outside engine/, proxy/ and plugin/",
                "obligation": "retain licence and NOTICE-equivalent attribution; state changes if redistributed",
            },
            "bsl_nonproduction": {
                "decision": EXCLUDE,
                "licence": "BUSL-1.1",
                "covers": "engine/**, proxy/**, plugin/** (rtk-engine, rtk-proxy, rtk-plugin)",
                "grant_quote": (
                    _BSL_GRANT_QUOTE
                    + " Additional Use Grant (engine): "
                    + _BSL_ADDITIONAL_USE_ENGINE
                ),
                "allows": (
                    "copying, modification, derivative works, redistribution, and non-production use; "
                    "production use only inside RTK's own rtk/rtk-proxy binaries under the Additional Use Grant"
                ),
                "does_not_allow": (
                    "offering the work or a derivative to third parties as a paid or hosted product or "
                    "service; use outside the Additional Use Grant (a commercial licence is required)"
                ),
                "change_date": "2030-09-09",
                "change_license": "Apache-2.0",
                "why_excluded": (
                    "the class is source-available, not OSI-open-source, and the corpus class folds "
                    "everything into one internal-ingestion bucket; folding BSL bytes into an "
                    "Apache-2.0 include would misstate what the grant covers"
                ),
            },
        },
    }


# ---------------------------------------------------------------------- git access


def _git(source: Path, *args: str, stdin: bytes | None = None) -> bytes:
    try:
        return subprocess.run(
            ["git", "-C", str(source), *args], check=True, capture_output=True, input=stdin
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise EligibilityError(f"not a usable Git source: {source}") from exc


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_objects(source: Path, object_ids: Sequence[str]) -> dict[str, bytes]:
    """Read committed blobs through one ``git cat-file --batch`` process."""
    ordered = list(dict.fromkeys(object_ids))
    if not ordered:
        return {}
    for object_id in ordered:
        if not re.fullmatch(r"[0-9a-f]{40,64}", object_id):
            raise EligibilityError(f"invalid object id: {object_id!r}")
    stream = _git(
        source, "cat-file", "--batch", stdin=b"".join(o.encode("ascii") + b"\n" for o in ordered)
    )
    blobs: dict[str, bytes] = {}
    position = 0
    for object_id in ordered:
        frame_end = stream.find(b"\n", position)
        if frame_end < 0:
            raise EligibilityError(f"truncated cat-file header for {object_id}")
        header = stream[position:frame_end].split()
        if len(header) == 2 and header[1] == b"missing":
            raise EligibilityError(f"missing object at pin: {object_id}")
        if len(header) != 3:
            raise EligibilityError(f"malformed cat-file header for {object_id}: {header!r}")
        if header[1] != b"blob":
            raise EligibilityError(f"tracked object is not a blob: {object_id}")
        size = int(header[2])
        start = frame_end + 1
        end = start + size
        if end > len(stream) or stream[end:end + 1] != b"\n":
            raise EligibilityError(f"truncated blob payload for {object_id}")
        blobs[object_id] = stream[start:end]
        position = end + 1
    if position != len(stream):
        raise EligibilityError("unexpected trailing bytes after cat-file --batch output")
    return blobs


def tree_sha256(entries: Iterable[Mapping[str, Any]]) -> str:
    """Recompute ``git-blob-path-sha256-v1`` exactly as the inventory does."""
    digest = hashlib.sha256()
    for entry in sorted(entries, key=lambda item: item["path"].encode("utf-8")):
        digest.update(entry["path"].encode("utf-8", "surrogateescape"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(entry["data"]).digest())
    return digest.hexdigest()


def tracked_path_listing_sha256(paths: Iterable[str]) -> str:
    """NUL-delimited tracked-path listing digest, the wave-1 convention."""
    return _sha256(b"\0".join(path.encode("utf-8", "surrogateescape") for path in paths) + b"\0")


def pinned_tree(work: SourceSpec, *, verify_pins: bool = True) -> list[dict[str, Any]]:
    """Read every committed blob of the pinned commit, refusing on any drift.

    HEAD equality and a clean worktree are always enforced. ``verify_pins=False``
    skips only the reviewed tracked-count and tree-hash pins, for synthetic
    fixtures whose counts are not the reviewed ones.
    """
    if not re.fullmatch(r"[0-9a-f]{40}", work.pinned_commit):
        raise EligibilityError(f"invalid commit pin: {work.pinned_commit!r}")
    if not work.repo.is_dir():
        raise EligibilityError(f"pinned source directory is missing: {work.repo}")
    head = _git(work.repo, "rev-parse", "HEAD").decode("ascii", "replace").strip()
    if head != work.pinned_commit:
        raise EligibilityError(
            f"pinned commit mismatch for {work.source_id}: HEAD is {head}, expected {work.pinned_commit}"
        )
    if _git(work.repo, "status", "--porcelain"):
        raise EligibilityError(f"pinned source is dirty: {work.repo}")

    listing = _git(work.repo, "ls-tree", "-r", "-z", work.pinned_commit)
    staged: list[tuple[str, str, str]] = []
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        metadata, raw_name = entry.split(b"\t", 1)
        fields = metadata.split()
        mode, object_id = fields[0].decode("ascii"), fields[2].decode("ascii")
        if mode not in ACCEPTED_MODES:
            raise EligibilityError(f"unsupported tracked object mode {mode} for {raw_name!r}")
        staged.append((os.fsdecode(raw_name), mode, object_id))
    paths = [path for path, _, _ in staged]
    if len(paths) != len(set(paths)):
        raise EligibilityError(f"duplicate tracked path at pin in {work.source_id}")

    blobs = _read_objects(work.repo, [object_id for _, _, object_id in staged])
    entries = [
        {"path": path, "git_mode": mode, "git_blob": object_id, "data": blobs[object_id]}
        for path, mode, object_id in staged
    ]
    if not verify_pins:
        return entries
    if len(entries) != work.tracked_file_count:
        raise EligibilityError(
            f"tracked file count mismatch for {work.source_id}: {len(entries)}, "
            f"expected {work.tracked_file_count}"
        )
    observed = tree_sha256(entries)
    if observed != work.tree_sha256:
        raise EligibilityError(
            f"tree hash mismatch for {work.source_id}: {observed}, expected {work.tree_sha256}"
        )
    return entries


# -------------------------------------------------------------------- classifying


def _is_nontext(data: bytes) -> bool:
    if b"\x00" in data:
        return True
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


def classify(
    source_id: str, path: str, data: bytes, git_mode: str = "100644"
) -> tuple[str, str]:
    """Classify one path and its blob. Return ``(status, rule_id)``.

    Path-based exclusions run first so a file is attributed to the licensing
    rule that excludes it; the shared safety overrides then run before any
    include decision, because an empty, binary or symlink object cannot be
    ingested whatever its scope.
    """
    work = spec(source_id)
    return _classify(work, path, data, git_mode)


def _classify(work: SourceSpec, path: str, data: bytes, git_mode: str) -> tuple[str, str]:
    if not isinstance(path, str) or not path or path.startswith("/") or ".." in path.split("/"):
        raise EligibilityError(f"invalid repository-relative path: {path!r}")
    if not isinstance(data, bytes):
        raise EligibilityError("file content must be bytes")
    if git_mode not in ACCEPTED_MODES:
        raise EligibilityError(f"unsupported tracked object mode {git_mode!r} for {path!r}")
    matched = work.rules.match(path)
    if matched is not None and matched.decision == EXCLUDE:
        return EXCLUDE, matched.id
    if git_mode not in REGULAR_MODES:
        return EXCLUDE, NONREGULAR_RULE_ID
    if not data:
        return EXCLUDE, EMPTY_RULE_ID
    if _is_nontext(data):
        return EXCLUDE, TEXT_RULE_ID
    if matched is None:
        return EXCLUDE, DEFAULT_RULE_ID
    return matched.decision, matched.id


def records(entries: Iterable[Mapping[str, Any]], source_id: str) -> list[dict[str, Any]]:
    """Build one record per tracked path, ordered by UTF-8 path bytes."""
    work = spec(source_id)
    built: list[dict[str, Any]] = []
    for entry in entries:
        path, data = entry["path"], entry["data"]
        git_mode = entry.get("git_mode", "100644")
        status, rule_id = _classify(work, path, data, git_mode)
        built.append(
            {
                "source_id": work.source_id,
                "path": path,
                "sha256": _sha256(data),
                "bytes": len(data),
                "loc": data.count(b"\n"),
                "status": status,
                "classification": status,
                "rule_id": rule_id,
                "git_blob": entry.get("git_blob"),
                "git_mode": git_mode,
            }
        )
    built.sort(key=lambda record: record["path"].encode("utf-8"))
    paths = [record["path"] for record in built]
    if len(paths) != len(set(paths)):
        raise EligibilityError("duplicate path after record construction")
    for record in built:
        if record["bytes"] < 0 or not 0 <= record["loc"] <= record["bytes"]:
            raise EligibilityError(f"loc/bytes invariant violated for {record['path']}")
        if record["status"] == ELIGIBLE and record["bytes"] <= 0:
            raise EligibilityError(f"zero-byte record marked eligible: {record['path']}")
    return built


def content_duplicates(files: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """Report identical content at distinct paths (planner identity/dedupe check)."""
    groups: dict[str, int] = {}
    for record in files:
        groups[record["sha256"]] = groups.get(record["sha256"], 0) + 1
    duplicated = {digest: count for digest, count in groups.items() if count > 1}
    return {"sha256_groups": len(duplicated), "paths": sum(duplicated.values())}


def _totals(files: Sequence[Mapping[str, Any]], field: str) -> dict[str, int]:
    totals = {ELIGIBLE: 0, EXCLUDE: 0}
    for record in files:
        totals[record["status"]] += record[field]
    return totals


def _license_evidence(
    work: SourceSpec, blobs: Mapping[str, bytes], *, require: bool = True
) -> list[dict[str, Any]]:
    evidence = []
    for item in work.license_evidence:
        data = blobs.get(item.path)
        if data is None:
            if not require:
                continue
            raise EligibilityError(
                f"licence evidence {item.path} is not tracked at the pin for {work.source_id}"
            )
        evidence.append(
            {
                "path": item.path,
                "sha256": _sha256(data),
                "bytes": len(data),
                "license_id": item.license_id,
                "scope": item.scope,
            }
        )
    return evidence


def build_document(
    work: SourceSpec,
    entries: Sequence[Mapping[str, Any]],
    *,
    head: str,
    tracked_path_listing_sha256: str,
    working_tree_clean: bool = True,
    require_license_evidence: bool = True,
) -> dict[str, Any]:
    """Assemble the per-source artifact from already-read entries.

    ``require_license_evidence`` is turned off only for synthetic fixtures that
    cannot carry the real licence files; for a real pinned source a missing
    evidence path always refuses.
    """
    files = records(entries, work.source_id)
    blobs = {entry["path"]: entry["data"] for entry in entries}
    counts = {ELIGIBLE: 0, EXCLUDE: 0}
    counts_by_rule = dict.fromkeys(work.rules.rule_ids, 0)
    for record in files:
        counts[record["status"]] += 1
        counts_by_rule[record["rule_id"]] += 1
    excluded_breakdown: dict[str, dict[str, int]] = {}
    for record in files:
        if record["status"] != EXCLUDE:
            continue
        scope = record["path"].split("/", 1)[0] + "/" if "/" in record["path"] else "<root files>"
        bucket = excluded_breakdown.setdefault(scope, {"files": 0, "bytes": 0})
        bucket["files"] += 1
        bucket["bytes"] += record["bytes"]
    return {
        "schema": SCHEMA,
        "artifact_kind": ARTIFACT_KIND,
        "source_id": work.source_id,
        "source_root": str(work.repo),
        "head": head,
        "working_tree_clean": working_tree_clean,
        "tracked_file_count": len(files),
        "tracked_path_listing_sha256": tracked_path_listing_sha256,
        "pinned": {
            "commit": work.pinned_commit,
            "tracked_file_count": work.tracked_file_count,
            "tree_sha256": work.tree_sha256,
            "rule_source": work.rule_source,
        },
        "artifact_use": ARTIFACT_USE,
        "license_summary": work.license_summary,
        "license_evidence": _license_evidence(
            work, blobs, require=require_license_evidence
        ),
        "license_classes": license_class_notes(work.source_id)["classes"],
        "rule_order": list(work.rules.rule_ids),
        "rule_decisions": dict(work.rules.decisions),
        "rules": [
            {
                "id": rule.id,
                "decision": rule.decision,
                "reason": rule.reason,
                "prefixes": list(rule.prefixes),
                "exact_paths": list(rule.exact_paths),
                "suffixes": list(rule.suffixes),
            }
            for rule in work.rules.rules
        ],
        "summary": {
            "by_status": dict(counts),
            "eligible_bytes": _totals(files, "bytes")[ELIGIBLE],
            "excluded_bytes": _totals(files, "bytes")[EXCLUDE],
            "eligible_loc": _totals(files, "loc")[ELIGIBLE],
            "excluded_loc": _totals(files, "loc")[EXCLUDE],
            "rule_counts": {key: value for key, value in counts_by_rule.items() if value},
        },
        "counts": counts,
        "bytes_by_classification": _totals(files, "bytes"),
        "loc_by_classification": _totals(files, "loc"),
        "counts_by_rule": counts_by_rule,
        "excluded_breakdown": dict(sorted(excluded_breakdown.items())),
        "content_duplicates": content_duplicates(files),
        "zero_byte_paths": [record["path"] for record in files if record["bytes"] == 0],
        "loc_convention": "loc = blob_bytes.count(b'\\n') on the committed blob; raw newline count.",
        "eligibility_decided_here": True,
        "admitted": False,
        "materialized": False,
        "limitations": list(LIMITATIONS),
        "files": files,
    }


def evaluate_spec(
    work: SourceSpec, *, verify_pins: bool = True, require_license_evidence: bool = True
) -> dict[str, Any]:
    """Evaluate one already-built spec against its pinned tracked tree."""
    entries = pinned_tree(work, verify_pins=verify_pins)
    paths = [entry["path"] for entry in entries]
    return build_document(
        work,
        entries,
        head=work.pinned_commit,
        tracked_path_listing_sha256=tracked_path_listing_sha256(paths),
        require_license_evidence=require_license_evidence,
    )


def evaluate(
    source_id: str,
    repo: str | os.PathLike[str] | None = None,
    pin: str | None = None,
    *,
    verify_pin: bool = True,
    require_license_evidence: bool | None = None,
) -> dict[str, Any]:
    """Evaluate a reviewed rule set against a pinned tracked tree.

    ``verify_pin=False`` is only for synthetic fixtures whose count and tree
    hash are not the reviewed ones; the HEAD and clean-worktree refusals always
    apply, and the licence-evidence requirement follows ``verify_pin`` unless
    it is set explicitly.
    """
    work = spec(source_id)
    if repo is not None or pin is not None:
        work = fixture_spec(
            source_id,
            work.repo if repo is None else repo,
            work.pinned_commit if pin is None else pin,
            tracked_file_count=work.tracked_file_count,
            tree_sha256=work.tree_sha256,
        )
    return evaluate_spec(
        work,
        verify_pins=verify_pin,
        require_license_evidence=(
            verify_pin if require_license_evidence is None else require_license_evidence
        ),
    )


def write_json(document: Mapping[str, Any], destination: str | os.PathLike[str]) -> Path:
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(document, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    return target


def write_source_document(work: SourceSpec, destination: str | os.PathLike[str]) -> int:
    """Evaluate one source and write its artifact; return a process exit code."""
    try:
        document = evaluate_spec(work)
    except EligibilityError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    write_json(document, destination)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Emit per-file internal-ingestion eligibility for pm-skills, rtk, skills or superpowers."
    )
    parser.add_argument(
        "--source-id",
        action="append",
        default=None,
        help="source to evaluate (repeatable); default: all four",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path(".superpowers/finish-loop/wave5"),
        help="directory for <source_id>-eligibility.json",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    requested = args.source_id or sorted(SOURCES)
    unknown = [name for name in requested if name not in SOURCES]
    if unknown:
        print(f"error: unknown source id(s): {', '.join(unknown)}", file=sys.stderr)
        return 2
    status = 0
    for source_id in requested:
        work = SOURCES[source_id]
        destination = args.out_dir / f"{source_id}-eligibility.json"
        code = write_source_document(work, destination)
        status = status or code
        if code == 0:
            document = json.loads(destination.read_text(encoding="utf-8"))
            print(
                json.dumps(
                    {
                        "source_id": source_id,
                        "head": document["head"],
                        "tracked": document["tracked_file_count"],
                        "counts": document["counts"],
                        "bytes_by_classification": document["bytes_by_classification"],
                        "loc_by_classification": document["loc_by_classification"],
                        "artifact": str(destination),
                    },
                    indent=2,
                )
            )
    return status


__all__ = [
    "ARTIFACT_KIND",
    "ARTIFACT_USE",
    "ELIGIBLE",
    "EXCLUDE",
    "EligibilityError",
    "LIMITATIONS",
    "SCHEMA",
    "SOURCES",
    "LicenseEvidence",
    "Rule",
    "RuleSet",
    "SourceSpec",
    "build_document",
    "build_parser",
    "classify",
    "content_duplicates",
    "evaluate",
    "evaluate_spec",
    "fixture_spec",
    "license_class_notes",
    "main",
    "pinned_tree",
    "records",
    "spec",
    "tracked_path_listing_sha256",
    "tree_sha256",
    "write_json",
    "write_source_document",
]


if __name__ == "__main__":
    raise SystemExit(main())
