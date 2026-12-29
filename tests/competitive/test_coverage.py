"""L-015: a cross-product metric is unreadable without each product's accepted-file count.

run10 measured three products against one 100-file L1 corpus and each ingested a
different subset — KYC **45/100**, graphify **82/100**, codegraph **26/100**
(``docs/research/l1-run10-verification.md`` D5).  The counts lived only in
``raw/*/ingest.stdout``; neither the ledger row nor the report declared them, so every
cross-product number silently compared different inputs.

These tests pin the parser against the real run10 stdout shapes and pin the fallback:
a product that prints no count yields ``BELUM TERUKUR``, never a guessed number.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from bench.competitive.coverage import (
    BELUM_TERUKUR,
    COVERAGE_SCHEMA,
    count_corpus_files,
    coverage_line,
    parse_coverage,
    validate_coverage,
)

REPO = Path(__file__).resolve().parents[2]
RUN10_RAW = REPO / ".cache" / "competitive-acquisition" / "benchmarks" / "L1" / "run10" / "raw"

# run10 karma: kyc's ingest stdout is a JSON document whose ``stats`` block carries
# scanned/proposed/failed.  45 proposed of 100 scanned, 55 failed.
KYC_STDOUT = json.dumps({
    "status": "proposal", "extraction_version": 1, "truncated": True,
    "stats": {"deleted": 0, "failed": 55, "proposed": 45, "scanned": 100, "skipped": 0},
    "files": [
        {"relpath": "a.py", "status": "proposed", "sha256": "a" * 64, "size": 10},
        {"relpath": "LICENSE", "status": "failed", "sha256": "b" * 64, "size": 11},
    ],
})

# graphify: skips by declaration, and it names the reason.
GRAPHIFY_STDOUT = (
    "Re-extracting code files in input (no LLM needed)...\n"
    "[graphify watch] 18 file(s) not classified (no supported extension or shebang), "
    "skipped: .dockerignore, .gitattributes, .gitignore, CODEOWNERS, Dockerfile, LICENSE (+12 more)\n"
    "[graphify watch] Rebuilt: 1177 nodes, 1342 edges, 87 communities\n"
)

# codegraph: one number, no reason for the files it did not index.
CODEGRAPH_STDOUT = (
    "\u250c  Initializing CodeGraph\n"
    "\u2502\n"
    "\u25c6  Initialized in /tmp/rep1/input\n"
    "\u2502\n"
    "Scanning files...\nParsing code...\nResolving refs...\nLinking dynamic dispatch...\n"
    "\u2502\n"
    "\u25c6  Indexed 26 files\n"
    "\u2502\n"
    "\u25cf  139 nodes, 333 edges in 1.0s\n"
)


def test_kyc_coverage_is_read_from_its_own_stats_block() -> None:
    cov = parse_coverage("kyc", KYC_STDOUT, corpus_files=100)
    assert cov["product"] == "kyc"
    assert cov["corpus_files"] == 100
    assert cov["scanned_files"] == 100
    assert cov["accepted_files"] == 45
    assert cov["rejected_files"] == 55
    assert cov["status"] == "DECLARED"
    # kyc emits no per-file failure code in this output: the reason is undeclared, and says so
    assert cov["reject_reason"].startswith("UNDECLARED")
    assert cov["source"] == "ingest.stdout:stats"


def test_graphify_coverage_is_read_from_its_skip_line_and_names_the_reason() -> None:
    cov = parse_coverage("graphify", GRAPHIFY_STDOUT, corpus_files=100)
    assert cov["accepted_files"] == 82
    assert cov["rejected_files"] == 18
    assert "no supported extension or shebang" in cov["reject_reason"]
    assert cov["reject_reason"] != "UNDECLARED"
    assert cov["source"] == "ingest.stdout:not-classified"


def test_codegraph_coverage_is_read_from_its_indexed_count() -> None:
    cov = parse_coverage("codegraph", CODEGRAPH_STDOUT, corpus_files=100)
    assert cov["accepted_files"] == 26
    assert cov["rejected_files"] == 74
    assert cov["reject_reason"].startswith("UNDECLARED")
    assert cov["source"] == "ingest.stdout:indexed"


def test_unparsed_stdout_yields_belum_terukur_rather_than_a_guess() -> None:
    """A run whose product printed nothing countable must not be reported as 100 %."""
    cov = parse_coverage("codegraph", "no counts here\n", corpus_files=100)
    assert cov["accepted_files"] is None
    assert cov["rejected_files"] is None
    assert cov["status"] == BELUM_TERUKUR
    assert cov["reject_reason"]
    errors = validate_coverage({"products": {"kyc": parse_coverage("kyc", KYC_STDOUT, corpus_files=100),
                                             "graphify": parse_coverage("graphify", GRAPHIFY_STDOUT, corpus_files=100),
                                             "codegraph": cov}}, products=("kyc", "graphify", "codegraph"))
    assert any("codegraph" in e for e in errors)


def test_kyc_reject_reason_is_declared_only_when_the_codes_account_for_every_failure() -> None:
    """A per-file table that covers 11 of 55 failures must not be quoted as the reason."""
    partial = json.dumps({"stats": {"scanned": 100, "proposed": 45, "failed": 55},
                          "files": [{"relpath": "LICENSE", "status": "failed",
                                     "error_code": "UNSUPPORTED_MEDIA_TYPE"}]})
    assert parse_coverage("kyc", partial, corpus_files=100)["reject_reason"].startswith(
        "UNDECLARED")

    complete = json.dumps({
        "stats": {"scanned": 100, "proposed": 45, "failed": 55},
        "files": [{"relpath": f"f{i}", "status": "failed",
                   "error_code": "UNSUPPORTED_MEDIA_TYPE"} for i in range(55)],
    })
    reason = parse_coverage("kyc", complete, corpus_files=100)["reject_reason"]
    assert "UNSUPPORTED_MEDIA_TYPE ×55" in reason


def test_kyc_malformed_json_does_not_raise() -> None:
    cov = parse_coverage("kyc", "{not json", corpus_files=100)
    assert cov["accepted_files"] is None
    assert cov["status"] == BELUM_TERUKUR


def test_no_denominator_is_not_full_coverage() -> None:
    """An unknown corpus must not make 'no skip line' read as 'accepted everything'."""
    cov = parse_coverage("graphify", GRAPHIFY_STDOUT, corpus_files=0)
    assert cov["accepted_files"] is None
    assert cov["status"] == BELUM_TERUKUR


def test_coverage_is_declared_against_the_corpus_not_against_a_product_claim() -> None:
    """A product may accept more files than it scanned; the corpus is the denominator declared."""
    cov = parse_coverage("kyc", json.dumps({"stats": {"scanned": 100, "proposed": 45, "failed": 55}}),
                         corpus_files=100)
    assert cov["corpus_files"] == 100
    assert validate_coverage({"products": {p: cov for p in ("kyc", "graphify", "codegraph")}}) == []


def test_coverage_line_names_the_split_for_a_table_reader() -> None:
    line = coverage_line(parse_coverage("kyc", KYC_STDOUT, corpus_files=100))
    assert "45/100" in line
    assert "55" in line
    undeclared = coverage_line(parse_coverage("codegraph", "nothing", corpus_files=100))
    assert BELUM_TERUKUR in undeclared


def test_count_corpus_files_ignores_the_corpus_metadata() -> None:
    root = Path(__file__).resolve().parent / "_coverage_corpus"
    if root.exists():
        import shutil
        shutil.rmtree(root)
    (root / "sub").mkdir(parents=True)
    (root / "a.py").write_text("x = 1\n")
    (root / "sub" / "b.md").write_text("# b\n")
    (root / "manifest.json").write_text("{}")
    assert count_corpus_files(root) == 2
    assert COVERAGE_SCHEMA == "competitive.product-coverage.v1"


@pytest.mark.parametrize("product", ("kyc", "graphify", "codegraph"))
def test_real_run10_stdout_parses_to_the_verified_counts(product: str) -> None:
    """D5's numbers, recomputed from the run this defect was found in (read-only)."""
    path = RUN10_RAW / product / "rep1" / "ingest.stdout"
    if not path.is_file():
        pytest.skip(f"{path} not present on this host")
    cov = parse_coverage(product, path.read_text(encoding="utf-8", errors="replace"),
                         corpus_files=100)
    expected = {"kyc": 45, "graphify": 82, "codegraph": 26}[product]
    assert cov["accepted_files"] == expected
    assert cov["status"] == "DECLARED"
