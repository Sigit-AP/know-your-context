"""Contract tests for the owner decision packet's fail-closed policy."""
from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

PACKET = Path("docs/research/license-owner-decision-packet.md")
SOURCE_IDS = {
    "graphify",
    "codegraph",
    "headroom",
    "pm-skills",
    "rtk",
    "skills",
    "superpowers",
}
REQUIRED_FIELDS = (
    "source_id",
    "source_url",
    "pinned_revision",
    "selected_scope",
    "license_identifier",
    "license_evidence_paths",
    "owner_reviewer",
    "decision",
    "decision_date",
    "approval_reference",
    "reviewed_manifest_sha256",
    "eligibility",
)


def _eligibility_for(record: Mapping[str, object]) -> str:
    """Apply the packet's conservative rule to a decision record."""
    if any(not record.get(field) for field in REQUIRED_FIELDS):
        return "BLOCKED"
    if record["decision"] != "APPROVE":
        return "BLOCKED"
    return "ELIGIBLE"


def test_packet_covers_every_source_and_restricted_rtk_subtree() -> None:
    text = PACKET.read_text(encoding="utf-8")

    for source_id in SOURCE_IDS:
        assert f"`{source_id}`" in text
    assert "`rtk/engine`" in text
    assert "`rtk/proxy`" in text
    assert "**BLOCKED / REVIEW_REQUIRED**" in text


def test_incomplete_owner_decision_cannot_be_eligible() -> None:
    complete: dict[str, object] = {field: "recorded" for field in REQUIRED_FIELDS}
    complete["decision"] = "APPROVE"
    complete["eligibility"] = "ELIGIBLE"
    assert _eligibility_for(complete) == "ELIGIBLE"

    for missing in REQUIRED_FIELDS:
        incomplete = complete.copy()
        incomplete[missing] = ""
        assert _eligibility_for(incomplete) == "BLOCKED", missing


def test_non_approval_and_missing_reviewer_fail_closed() -> None:
    record: dict[str, object] = {field: "recorded" for field in REQUIRED_FIELDS}
    record["decision"] = "REQUEST_CHANGES"
    assert _eligibility_for(record) == "BLOCKED"

    record["decision"] = "APPROVE"
    record["owner_reviewer"] = None
    assert _eligibility_for(record) == "BLOCKED"


def test_packet_explicitly_forbids_inferred_approval() -> None:
    text = PACKET.read_text(encoding="utf-8")

    assert "Incomplete means:" in text
    assert "eligibility = BLOCKED" in text
    assert "never `ELIGIBLE` by default" in text
    assert "This packet records no owner approval" in text
    assert "benchmark status remains `BELUM TERUKUR`" in text
