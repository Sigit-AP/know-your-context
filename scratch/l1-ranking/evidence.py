"""Source-derived evidence for the K-2 found-but-low-ranked study.

Throwaway research code. It reads repositories, never product code, and emits
only records that can be tied back to a file path and line.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any

_WORD = re.compile(r"[A-Za-z0-9_]+")
_CAMEL_1 = re.compile(r"([a-z0-9])([A-Z](?=[a-z]))")
_CAMEL_2 = re.compile(r"([A-Z]+)([A-Z][a-z])")

# Generic issue/reporting vocabulary. Kept deliberately small: aggressive
# stop-wording can manufacture an evidence gap that is not there.
STOP = {
    "about",
    "after",
    "again",
    "against",
    "also",
    "always",
    "because",
    "been",
    "before",
    "being",
    "below",
    "between",
    "both",
    "call",
    "called",
    "case",
    "class",
    "code",
    "could",
    "currently",
    "does",
    "doesn",
    "during",
    "each",
    "error",
    "even",
    "every",
    "expected",
    "file",
    "files",
    "following",
    "from",
    "function",
    "have",
    "having",
    "here",
    "into",
    "issue",
    "just",
    "line",
    "lines",
    "more",
    "most",
    "much",
    "must",
    "need",
    "only",
    "other",
    "over",
    "python",
    "rather",
    "return",
    "returns",
    "same",
    "self",
    "should",
    "some",
    "such",
    "than",
    "that",
    "their",
    "then",
    "there",
    "these",
    "they",
    "this",
    "those",
    "through",
    "traceback",
    "under",
    "using",
    "value",
    "values",
    "very",
    "want",
    "were",
    "what",
    "when",
    "where",
    "which",
    "while",
    "with",
    "would",
    "your",
    "py",
    "def",
    "assert",
    "exception",
    "failed",
    "fails",
    "failure",
    "problem",
    "result",
    "results",
    "test",
    "tests",
    "use",
    "used",
}


def tokens(text: str) -> set[str]:
    """Case-folded identifier-aware tokens; exact match only downstream."""
    out: set[str] = set()
    for original in _WORD.findall(text):
        split = original if original.isupper() else _CAMEL_2.sub(r"\1 \2", _CAMEL_1.sub(r"\1 \2", original))
        for raw in _WORD.findall(split):
            low = raw.lower().strip("_")
            if len(low) < 3 or low.isdigit() or low in STOP:
                continue
            for part in low.split("_"):
                if len(part) >= 3 and not part.isdigit() and part not in STOP:
                    out.add(part)
    return out


def _parsed(code: str) -> ast.AST | None:
    try:
        return ast.parse(code)
    except SyntaxError, ValueError:
        return None


def _first_line(doc: str) -> str:
    for line in doc.splitlines():
        if line.strip():
            return line.strip()
    return ""


def _signature(code_lines: list[str], node: ast.AST) -> str:
    body = getattr(node, "body", [])
    end = body[0].lineno - 1 if body and body[0].lineno > node.lineno else node.lineno
    return " ".join(line.strip() for line in code_lines[node.lineno - 1 : max(node.lineno, end)])


def symbols(code: str) -> list[dict[str, Any]]:
    """Module plus every class/function, with source-derived channel views."""
    tree = _parsed(code)
    if tree is None:
        return []
    lines = code.splitlines()
    records: list[dict[str, Any]] = []
    module_doc = ast.get_docstring(tree, clean=False) or ""
    records.append(
        {
            "kind": "module",
            "name": "<module>",
            "path": "",
            "line": 1,
            "docstring": module_doc,
            "doc1": _first_line(module_doc),
            "signature": "",
            "signature_without_name": "",
        }
    )
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        doc = ast.get_docstring(node, clean=False) or ""
        signature = _signature(lines, node)
        records.append(
            {
                "kind": "class" if isinstance(node, ast.ClassDef) else "function",
                "name": node.name,
                "path": "",
                "line": node.lineno,
                "docstring": doc,
                "doc1": _first_line(doc),
                "signature": signature,
                "signature_without_name": re.sub(rf"\b{re.escape(node.name)}\b", " ", signature),
            }
        )
    return records


def file_views(code: str, path: str = "") -> dict[str, str]:
    syms = symbols(code)
    stem_tokens = " ".join(sorted(tokens(Path(path).stem))) if path else ""
    return {
        "docstring": "\n".join(s["docstring"] for s in syms if s["docstring"]),
        "doc1": "\n".join(s["doc1"] for s in syms if s["doc1"]),
        "signature": "\n".join(s["signature"] for s in syms if s["signature"]),
        "signature_without_names": "\n".join(s["signature_without_name"] for s in syms if s["signature_without_name"]),
        "symbol_names": " ".join(s["name"] for s in syms),
        "name": " ".join([stem_tokens, *(s["name"] for s in syms)]),
        "kind": " ".join(s["kind"] for s in syms),
        "path": path,
    }


def _top_symbol(syms: list[dict[str, Any]], issue: set[str], path: str) -> dict[str, Any]:
    best: dict[str, Any] | None = None
    for sym in syms:
        view = " ".join([sym["name"], sym["docstring"], sym["signature"]])
        hits = issue & tokens(view)
        item = {
            "kind": sym["kind"],
            "name": sym["name"],
            "line": sym["line"],
            "path": path,
            "shared_issue_terms": sorted(hits),
            "signature": sym["signature"][:240],
        }
        if best is None or (len(hits), -item["line"]) > (
            len(best["shared_issue_terms"]),
            -best["line"],
        ):
            best = item
    return best or {
        "kind": "none",
        "name": "",
        "line": None,
        "path": path,
        "shared_issue_terms": [],
        "signature": "",
    }


def instance_evidence(
    qid: str,
    issue: str,
    gold: str,
    tree: Path,
    ranked: list[str],
) -> dict[str, Any]:
    """Evidence record for one instance. ``ranked`` is the untouched KYC top-10."""
    issue_terms = tokens(issue)
    cache: dict[str, dict[str, str]] = {}

    def views(rel: str) -> dict[str, str]:
        if rel not in cache:
            source = tree / rel
            cache[rel] = file_views(source.read_text(encoding="utf-8", errors="replace"), rel)
        return cache[rel]

    gold_views = views(gold)
    docstring_hits = issue_terms & tokens(gold_views["docstring"])
    doc1_hits = issue_terms & tokens(gold_views["doc1"])
    signature_hits = issue_terms & tokens(gold_views["signature"])
    signature_without_name_hits = issue_terms & tokens(gold_views["signature_without_names"])
    symbol_names = tokens(gold_views["symbol_names"])
    symbol_name_only = (issue_terms & symbol_names) - docstring_hits - signature_hits
    name_hits = issue_terms & tokens(gold_views["name"])
    path_tokens = tokens(" ".join(Path(gold).with_suffix("").parts))
    path_hits = issue_terms & path_tokens
    gold_rank = ranked.index(gold) + 1 if gold in ranked else None

    outrankers: list[dict[str, Any]] = []
    for rank, rel in enumerate(ranked[: (gold_rank - 1) if gold_rank else 0], start=1):
        source = tree / rel
        code = source.read_text(encoding="utf-8", errors="replace")
        syms = symbols(code)
        outrankers.append(
            {
                "rank": rank,
                "path": rel,
                "top_symbol": _top_symbol(syms, issue_terms, rel),
                "path_terms": sorted(issue_terms & tokens(" ".join(Path(rel).with_suffix("").parts))),
                "file_doc1": sorted(issue_terms & tokens("\n".join(s["doc1"] for s in syms))),
            }
        )

    return {
        "qid": qid,
        "found": gold_rank is not None,
        "gold_rank": gold_rank,
        "gold": {
            "path": gold,
            "docstring_hits": sorted(docstring_hits),
            "doc1_hits": sorted(doc1_hits),
            "signature_hits": sorted(signature_hits),
            "signature_without_name_hits": sorted(signature_without_name_hits),
            "symbol_name_only": sorted(symbol_name_only),
            "name_tokens": sorted(name_hits),
            "path_tokens": sorted(path_hits),
            "top_symbol": _top_symbol(
                symbols((tree / gold).read_text(encoding="utf-8", errors="replace")),
                issue_terms,
                gold,
            ),
        },
        "issue_term_count": len(issue_terms),
        "outrankers": outrankers,
        "ranked": ranked,
    }


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n")
