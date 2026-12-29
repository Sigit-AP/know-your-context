from pathlib import Path

SYNTHESIS = Path("docs/research/license-review-synthesis.md")


def test_synthesis_is_fail_closed_and_has_no_eligible_rows() -> None:
    text = SYNTHESIS.read_text()

    assert "**Disposition: BLOCKED / REVIEW_REQUIRED.**" in text
    assert "`ELIGIBLE` is permitted only" in text
    assert "No such decision is present" in text
    assert "| **ELIGIBLE** |" not in text


def test_synthesis_covers_all_three_groups_and_sources() -> None:
    text = SYNTHESIS.read_text()

    for group in ("Group A", "Group B", "Group C"):
        assert group in text
    for source in ("Graphify", "CodeGraph", "Headroom", "pm-skills", "RTK", "skills", "superpowers"):
        assert source in text


def test_synthesis_preserves_rtk_bsl_scope_and_restrictions() -> None:
    text = SYNTHESIS.read_text()

    assert "RTK `engine` component" in text
    assert "RTK `proxy` component" in text
    assert "Business Source License 1.1" in text
    assert "Current BSL restrictions apply" in text
    assert "2030-09-09" in text
    assert "later change license does not remove them" in text


def test_each_matrix_row_is_review_required_or_blocked() -> None:
    text = SYNTHESIS.read_text()
    rows = [line for line in text.splitlines() if line.startswith("| ") and "---" not in line]
    source_rows = [row for row in rows if row.split("|", 2)[1].strip() not in {"Group", ""}]

    assert source_rows
    assert all("**BLOCKED**" in row or "**REVIEW_REQUIRED**" in row for row in source_rows)
    assert not any("**ELIGIBLE**" in row for row in source_rows)
