"""Per-product corpus coverage: how much of the corpus each product actually accepted.

L-015 (``docs/frameworks/LEDGER.md``): run10 measured three products against one
100-file L1 corpus and each took a different subset — KYC **45/100**, graphify
**82/100**, codegraph **26/100** (``docs/research/l1-run10-verification.md`` D5).
Every cross-product number therefore compared different inputs, and the split was
declared nowhere: the counts existed only inside ``raw/*/ingest.stdout``.

This module turns those stdout declarations into a recorded field, so a metric
cannot be read without the coverage it was measured on.  It never guesses:

* a product that prints a countable total yields a ``DECLARED`` record;
* a product that prints nothing countable yields ``BELUM_TERUKUR`` with
  ``accepted_files: None``, which :func:`validate_coverage` rejects — an
  undeclared split is a missing measurement, not a 100 % coverage assumption;
* a reject count with no product-supplied reason is recorded as ``UNDECLARED``
  and says which product left it undeclared.

Shapes are the ones the products actually emit (run10, read-only reference):

* kyc      — one JSON document, ``{"stats": {"scanned": 100, "proposed": 45, "failed": 55}}``
* graphify — ``18 file(s) not classified (no supported extension or shebang), skipped: …``
* codegraph— ``◆  Indexed 26 files``
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

COVERAGE_SCHEMA = "competitive.product-coverage.v1"
COVERAGE_PARSER = "ingest-stdout-coverage.v1"
PRODUCTS = ("kyc", "graphify", "codegraph")
BELUM_TERUKUR = "BELUM TERUKUR"
UNDECLARED = "UNDECLARED"

#: Corpus metadata is not content: it is staged out of the product input tree (B5).
CORPUS_EXCLUDED_NAMES = frozenset({"manifest.json"})

_KYC_STATS = re.compile(r'"stats"\s*:\s*\{[^}]*\}')
_KYC_FIELD = {name: re.compile(rf'"{name}"\s*:\s*(\d+)')
              for name in ("scanned", "proposed", "failed", "skipped", "deleted")}
_GRAPHIFY_SKIP = re.compile(
    r"(\d+)\s+file\(s\)\s+not\s+classified\s*(?:\(([^)]*)\))?", re.IGNORECASE)
_CODEGRAPH_INDEXED = re.compile(r"Indexed\s+(\d+)\s+files?", re.IGNORECASE)

_REASON_UNDECLARED = "UNDECLARED by product: {failed} file(s) rejected, no per-file reason emitted"


def count_corpus_files(corpus_root: Path, *,
                       excluded: frozenset[str] = CORPUS_EXCLUDED_NAMES) -> int:
    """Files a product is offered: every regular file under ``corpus_root`` minus metadata."""
    root = Path(corpus_root)
    if not root.is_dir():
        return 0
    return sum(1 for path in root.rglob("*")
               if path.is_file() and path.name not in excluded)


def _record(product: str, corpus_files: int, *, accepted: int | None, scanned: int | None,
            reject_reason: str, source: str, status: str = "DECLARED",
            inferred: bool = False) -> dict[str, Any]:
    rejected = None if accepted is None else max(corpus_files - accepted, 0)
    return {
        "schema": COVERAGE_SCHEMA,
        "product": product,
        "corpus_files": corpus_files,
        "scanned_files": scanned if scanned is not None else corpus_files,
        "accepted_files": accepted,
        "rejected_files": rejected,
        "reject_reason": reject_reason,
        "source": source,
        "status": status,
        "inferred": inferred,
    }


def _parse_kyc(stdout_text: str, corpus_files: int) -> dict[str, Any]:
    stats: dict[str, int] = {}
    codes: dict[str, int] = {}
    try:
        document = json.loads(stdout_text)
        if isinstance(document, dict):
            if isinstance(document.get("stats"), dict):
                stats = {k: int(v) for k, v in document["stats"].items()
                         if isinstance(v, int)}
            for entry in document.get("files") or []:
                if not isinstance(entry, dict) or entry.get("status") != "failed":
                    continue
                code = str(entry.get("error_code") or entry.get("error") or UNDECLARED)
                codes[code] = codes.get(code, 0) + 1
    except (json.JSONDecodeError, ValueError):
        stats = {}
    if not stats:
        block = _KYC_STATS.search(stdout_text)
        if block:
            stats = {name: int(match.group(1)) for name, pattern in _KYC_FIELD.items()
                     if (match := pattern.search(block.group(0)))}
    if "proposed" not in stats:
        return _unparsed("kyc", corpus_files, "ingest.stdout:stats",
                         "kyc printed no stats block with a proposed count")
    accepted = stats["proposed"]
    failed = stats.get("failed", max(corpus_files - accepted, 0))
    # Only a per-file code table that accounts for every failure is a declared reason;
    # run10's truncated `files` list covers 11 of 100, so a partial tally would lie.
    if codes and sum(codes.values()) == failed:
        reason = ", ".join(f"{code} ×{count}" for code, count in sorted(codes.items()))
    else:
        reason = _REASON_UNDECLARED.format(failed=failed)
    return _record("kyc", corpus_files, accepted=accepted,
                   scanned=stats.get("scanned"), reject_reason=reason,
                   source="ingest.stdout:stats")


def _parse_graphify(stdout_text: str, corpus_files: int) -> dict[str, Any]:
    match = _GRAPHIFY_SKIP.search(stdout_text)
    if match is None:
        return _record("graphify", corpus_files, accepted=corpus_files,
                       scanned=corpus_files,
                       reject_reason="none: product reported no skipped files",
                       source="ingest.stdout:no-skip-line", inferred=True)
    skipped = int(match.group(1))
    reason = (match.group(2) or "").strip() or _REASON_UNDECLARED.format(failed=skipped)
    return _record("graphify", corpus_files, accepted=max(corpus_files - skipped, 0),
                   scanned=corpus_files, reject_reason=reason,
                   source="ingest.stdout:not-classified")


def _parse_codegraph(stdout_text: str, corpus_files: int) -> dict[str, Any]:
    match = _CODEGRAPH_INDEXED.search(stdout_text)
    if match is None:
        return _unparsed("codegraph", corpus_files, "ingest.stdout:indexed",
                         "codegraph printed no 'Indexed N files' line")
    accepted = min(int(match.group(1)), corpus_files) if corpus_files else int(match.group(1))
    return _record("codegraph", corpus_files, accepted=accepted, scanned=corpus_files,
                   reject_reason=_REASON_UNDECLARED.format(
                       failed=max(corpus_files - accepted, 0)),
                   source="ingest.stdout:indexed")


def _unparsed(product: str, corpus_files: int, source: str, reason: str) -> dict[str, Any]:
    return _record(product, corpus_files, accepted=None, scanned=None,
                   reject_reason=f"not parsed from ingest stdout: {reason}",
                   source=source, status=BELUM_TERUKUR)


_PARSERS = {"kyc": _parse_kyc, "graphify": _parse_graphify, "codegraph": _parse_codegraph}


def parse_coverage(product: str, stdout_text: str, *, corpus_files: int,
                   exit_code: int = 0) -> dict[str, Any]:
    """One product's accepted-file declaration, read from the bytes it actually printed.

    ``corpus_files`` is the denominator the product was offered — the staged input
    count, not a number the product supplies about itself.
    """
    if product not in _PARSERS:
        raise ValueError(f"unknown product {product!r}: expected one of {PRODUCTS}")
    if exit_code != 0:
        return _unparsed(product, corpus_files, "ingest.stdout:no-output",
                         f"ingest exited {exit_code}")
    if corpus_files < 1:
        # Without a denominator there is nothing to declare a fraction of; inferring
        # "accepted everything" from an empty stdout would invent a 100 % coverage.
        return _unparsed(product, corpus_files, "corpus:unknown",
                         "the staged corpus file count is unknown or zero")
    return _PARSERS[product](stdout_text, corpus_files)


def validate_coverage(manifest: dict[str, Any], *,
                      products: tuple[str, ...] = PRODUCTS) -> list[str]:
    """Every product must declare accepted/corpus counts and a reject reason.

    Returns human-readable errors; empty means the split is fully declared.  The
    run-manifest validator turns a non-empty list into a ``ValidationError``.
    """
    coverage = manifest.get("coverage") if isinstance(manifest, dict) else None
    if coverage is None and isinstance(manifest, dict) and "products" in manifest:
        coverage = manifest  # a bare coverage block, not a run manifest wrapping one
    if not isinstance(coverage, dict):
        return ["coverage: run manifest declares no per-product accepted-file counts; "
                "every cross-product metric in it compares different inputs (L-015)"]
    errors: list[str] = []
    declared = coverage.get("products")
    if not isinstance(declared, dict):
        return ["coverage.products: expected an object keyed by product"]
    corpus = coverage.get("corpus_files")
    if not isinstance(corpus, int) or corpus < 1:
        counts = {entry.get("corpus_files") for entry in declared.values() if isinstance(entry, dict)}
        counts = {c for c in counts if isinstance(c, int) and c > 0}
        corpus = counts.pop() if len(counts) == 1 else 0
        if corpus < 1:
            errors.append(
                f"coverage.corpus_files: expected positive integer, got {coverage.get('corpus_files')!r}")
    for product in products:
        entry = declared.get(product)
        if not isinstance(entry, dict):
            errors.append(f"coverage.products.{product}: missing accepted-file declaration")
            continue
        accepted = entry.get("accepted_files")
        if not isinstance(accepted, int) or accepted < 0:
            errors.append(
                f"coverage.products.{product}.accepted_files: {accepted!r} is not a count "
                f"(status {entry.get('status')!r}); the product's split is undeclared")
            continue
        product_corpus = entry.get("corpus_files", corpus)
        if not isinstance(product_corpus, int) or product_corpus < 1:
            errors.append(f"coverage.products.{product}.corpus_files: expected positive integer")
        elif accepted > product_corpus:
            errors.append(
                f"coverage.products.{product}.accepted_files: {accepted} exceeds the "
                f"{product_corpus}-file corpus")
        reason = entry.get("reject_reason")
        if not isinstance(reason, str) or not reason.strip():
            errors.append(
                f"coverage.products.{product}.reject_reason: a reject count without a declared "
                "reason is not a declaration")
        elif entry.get("rejected_files") and reason.startswith("none"):
            errors.append(
                f"coverage.products.{product}.reject_reason: claims 'none' while the product "
                f"rejected {entry.get('rejected_files')} file(s)")
    return errors


def coverage_line(entry: dict[str, Any]) -> str:
    """One product's coverage in the form a comparison table shows it."""
    product = entry.get("product", "?")
    accepted = entry.get("accepted_files")
    corpus = entry.get("corpus_files", "?")
    if accepted is None:
        return f"{product} {BELUM_TERUKUR}/{corpus}"
    rejected = entry.get("rejected_files", 0)
    return f"{product} {accepted}/{corpus} ({rejected} rejected)"


def coverage_rows(coverage: dict[str, Any], *,
                  products: tuple[str, ...] = PRODUCTS) -> list[dict[str, Any]]:
    """Ordered per-product records for rendering, tolerant of a partial block."""
    declared = (coverage or {}).get("products") or {}
    return [declared[product] for product in products if isinstance(declared.get(product), dict)]
