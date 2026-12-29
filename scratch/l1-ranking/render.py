# ruff: noqa: E501 -- long literals are Markdown table rows, not executable logic
"""Render the K-2 report mechanically from the measured JSON artifacts."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

REPO = Path("/root/know-your-context")
HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
OUT = REPO / "docs/institutional/k2-ranking-research.md"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def yn(value: bool) -> str:
    return "yes" if value else "no"


def fmt(value: float) -> str:
    return f"{value:.6f}"


def terms(items: list[str]) -> str:
    return ", ".join(items) if items else "—"


def channel_rank(record: dict, channel: str) -> int | str:
    return record["channels"][channel]["rank"] or "—"


def main() -> int:
    evidence = json.loads((RESULTS / "evidence.json").read_text())
    proto = json.loads((RESULTS / "prototype.json").read_text())
    artifacts = json.loads((RESULTS / "channels.json").read_text())
    manifest = json.loads((REPO / "bench/institutional/results/swebench-run1/manifest.json").read_text())
    cg = {
        row["qid"]: row
        for row in (
            json.loads(line)
            for line in (REPO / "bench/institutional/results/swebench-run1/raw/codegraph.jsonl")
            .read_text()
            .splitlines()
            if line.strip()
        )
    }
    records = evidence["records"]
    found = [r for r in records if r["found"]]
    assert len(records) == 12 and len(found) == 7
    lines: list[str] = []
    add = lines.append
    add("# K-2 ranking research — found gold, missing evidence, and byte-priced channels")
    add("")
    add(
        "Status: **doc1 REJECTED; path-token control merits a separate validation cycle only**. "
        "Throwaway prototype, no `src/` change, no commit, no threshold change, no full-36 run."
    )
    add("")
    add("## Bottom line")
    add("")
    add(
        "The literal evidence gap exists: codegraph indexes docstrings and signatures, KYC does not. "
        "On the 7 small-tree instances where KYC finds gold, 7/7 gold files have issue terms in their "
        "first docstring lines that are absent from KYC's existing name/path token sets. But the causal "
        "hypothesis fails on this scope: all 4 below-rank-1 golds have an outranker with at least as much "
        "docstring evidence, and the cheapest new-text channel lowers MRR@10 from **0.308532 to 0.250000** "
        "and MRR|found from **0.528912 to 0.428571** despite costing only **16,384 B** and retaining both "
        "artifact wins."
    )
    add("")
    add(
        "A control that reuses existing path tokens moves in the opposite direction: **0.375000 MRR@10** "
        "(+0.066468) and **0.642857 MRR|found** (+0.113946), with **0 new source bytes**, 0 model tokens, "
        "and 0.244899 ms median in-process rerank cost. This is not a product win: it demotes three former "
        "rank-1 golds to rank 2 and regresses the 3-instance name-hint subset. It says the next hypothesis "
        "should be better use of existing name/path evidence, not a prose index."
    )
    add("")
    add(
        "The pooled measured facts remain binding and were not re-derived: MRR|found codegraph **0.6502**, "
        "graphify **0.5490**, KYC **0.4399**. This 12-instance study cannot explain or replace those pooled "
        "numbers; on its 7 found instances KYC actually beats codegraph on 4, ties 1, and loses 2."
    )
    add("")

    add("## 1. Scope, inputs, and method")
    add("")
    add(
        "Fixed before channel measurement in `scratch/l1-ranking/PREREGISTRATION.md`; the post-evidence "
        "prototype decision is in `scratch/l1-ranking/PLAN.md`. Scope is the 12 run-1 instances in "
        "flask/requests/seaborn/xarray. Rankings are the existing run-1 raw top-10 lists; no new index run "
        "was needed. Gold is the derived SWE-bench patch path. Queries use the same 512-character prefix."
    )
    add("")
    add("| Input | sha256 |")
    add("|---|---|")
    for label, path in (
        ("segment", REPO / ".cache/institutional/swebench-localization/segment.jsonl"),
        ("KYC raw run 1", REPO / "bench/institutional/results/swebench-run1/raw/kyc.jsonl"),
        ("codegraph raw run 1", REPO / "bench/institutional/results/swebench-run1/raw/codegraph.jsonl"),
        ("run-1 manifest", REPO / "bench/institutional/results/swebench-run1/manifest.json"),
        (
            "run-11 KYC baseline store",
            REPO / ".cache/competitive-acquisition/benchmarks/L1/run11/stores/kyc/rep1/kyc.sqlite3",
        ),
    ):
        add(f"| `{label}` | `{sha(path)}` |")
    add("")
    add(
        "Tokenization and AST views are implemented at `scratch/l1-ranking/evidence.py:123-156` and "
        ":158-221; per-instance extraction is `:241-307`. Exact normalized token overlap is used, with "
        "snake/camel splitting and a declared stop-word list. Signature hits are reported with declared "
        "names removed so existing symbol-name evidence is not mislabeled as new evidence. 'Novel' below "
        "means absent from the gold's existing name/path token sets; it does not mean codegraph used that "
        "term to produce its rank."
    )
    add("")

    add("## 2. Step 1 — per-instance evidence table")
    add("")
    add(
        "All 12 gold files have a full-docstring hit, a doc1 hit, a raw signature hit, a name/path hit. "
        "After declared names are removed, 11/12 retain a signature hit (6/7 found). No instance has an "
        "issue term that occurs only in symbol names while absent from docstrings/signatures."
    )
    add("")
    add(
        "| qid | KYC rank | codegraph rank | doc1 novel issue terms | signature-no-name novel terms | symbol-name-only | gold path hits |"
    )
    add("|---|---:|---:|---|---|---|---|")
    for r in records:
        qid = r["qid"]
        g = r["gold"]
        known = set(g["name_tokens"]) | set(g["path_tokens"])
        doc1_novel = sorted(set(g["doc1_hits"]) - known)
        sig_novel = sorted(set(g["signature_without_name_hits"]) - known)
        gold = g["path"]
        cg_ranked = cg[qid]["ranked"]
        cg_rank = cg_ranked.index(gold) + 1 if gold in cg_ranked else None
        add(
            f"| `{qid}` | {r['gold_rank'] or 'miss'} | {cg_rank or 'miss'} | {terms(doc1_novel)} | "
            f"{terms(sig_novel)} | {terms(g['symbol_name_only'])} | {terms(g['path_tokens'])} |"
        )
    add("")
    add(
        "Found-subset coverage: full docstring 7/7; doc1 7/7; raw signature 7/7; signature after declared-name "
        "removal 6/7; doc1 novel-to-name/path 7/7; symbol-name-only 0/7; path 7/7. Availability is therefore "
        "common, not a discriminating explanation by itself."
    )
    add("")

    add("### What outranks the gold")
    add("")
    add(
        "For each found gold below rank 1, the following table gives every file above it and the AST symbol "
        "with the largest exact issue-term overlap. `kind:name@line` is source-derived, not an inferred KYC "
        "score. The gold row is included for comparison. Rank-1 instances (`pallets__flask-4992`, "
        "`psf__requests-1963`, `psf__requests-2148`) have no outrankers."
    )
    add("")
    add("| qid | rank | path | top symbol `kind:name@line` | shared issue terms |")
    add("|---|---:|---|---|---|")
    for r in found:
        if r["gold_rank"] == 1:
            continue
        for o in r["outrankers"]:
            t = o["top_symbol"]
            add(
                f"| `{r['qid']}` | {o['rank']} | `{o['path']}` | `{t['kind']}:{t['name']}@{t['line']}` | "
                f"{', '.join(t['shared_issue_terms']) or '—'} |"
            )
        t = r["gold"]["top_symbol"]
        add(
            f"| `{r['qid']}` | **{r['gold_rank']} GOLD** | `{r['gold']['path']}` | "
            f"`{t['kind']}:{t['name']}@{t['line']}` | {', '.join(t['shared_issue_terms']) or '—'} |"
        )
    add("")
    add("| qid | gold doc1 hit count | maximum doc1 hit count above gold |")
    add("|---|---:|---:|")
    for r in found:
        if r["gold_rank"] == 1:
            continue
        maximum = max((len(o["file_doc1"]) for o in r["outrankers"]), default=0)
        add(f"| `{r['qid']}` | {len(r['gold']['doc1_hits'])} | {maximum} |")
    add("")
    add(
        "On 4/4 the maximum is at least the gold's count. This is direct counterevidence to 'KYC loses "
        "because only the gold has useful docstring evidence'. The evidence is present on competing files too."
    )
    add("")

    add("## 3. Step 2 — channels, independently priced")
    add("")
    add(
        "Pre-measurement prototype decision (`PLAN.md`): **GOOD 72.00 / BAD 34.00 / Net +38.00**, reversible "
        "scratch-only measurement. Each channel below was built separately twice on a fresh copy of the "
        "729,088 B run-11 store, using one contentless FTS5 table plus `VACUUM`; both repetitions have "
        "identical bytes and sha256. The WAL is closed/checkpointed before measurement. An earlier draft "
        "that measured before close produced zero deltas and was discarded, not reported as a result."
    )
    add("")
    add(
        "| channel | mechanism | rows / text B | standalone artifact B | Δ B | query-view Δ B | vs graphify | vs codegraph |"
    )
    add("|---|---|---:|---:|---:|---:|---|---|")
    mechanisms = {
        "doc1": "first physical line of each docstring",
        "signature": "declaration headers only",
        "name_stem": "split existing symbol/file-stem names",
        "path_tokens": "split existing path components",
    }
    for channel, info in artifacts["channels"].items():
        query_delta = 0 if channel in ("name_stem", "path_tokens") else "n/a — new text must be counted"
        add(
            f"| `{channel}` | {mechanisms[channel]} | {info['rows']} / {info['text_bytes']} | "
            f"{info['artifact_after']:,} | **+{info['delta_bytes']:,}** | {query_delta} | "
            f"{info['kyc_vs_graphify']['verdict']} ({info['kyc_vs_graphify']['delta_bytes']:+,} B) | "
            f"{info['kyc_vs_codegraph']['verdict']} ({info['kyc_vs_codegraph']['delta_bytes']:+,} B) |"
        )
    add("")
    add(
        "All four standalone variants remain **MENANG** against both opponents. Doc1 is the cheapest "
        "new-evidence channel at +16,384 B. Name/path need no additional source storage when implemented as "
        "query-time views; their +20,480 B column is the separately measured standalone-index upper bound, "
        "not a hidden cost assigned zero."
    )
    add("")

    add("## 4. Step 3 — prototype result")
    add("")
    add(
        "The fixed rule (`scratch/l1-ranking/proto.py:29-53`) counts distinct issue tokens per channel, then "
        "sorts by `(match_count DESC, baseline_rank ASC)`. It reranks only the existing KYC top-10; no file "
        "can enter, so found count and recall cannot improve. No weights were tuned after seeing scores."
    )
    add("")
    add("| variant | MRR@10 | Δ overall | MRR@10 \\| baseline-found (n=7) | Δ found | found before→after |")
    add("|---|---:|---:|---:|---:|---:|")
    add(
        f"| baseline | {fmt(proto['scope']['baseline_mrr@10'])} | — | {fmt(proto['scope']['baseline_mrr_found'])} | — | 7→7 |"
    )
    for channel in ("doc1", "signature", "name_stem", "path_tokens"):
        row = proto["channels"][channel]
        add(
            f"| `{channel}` | {fmt(row['mrr@10'])} | {row['mrr_delta']:+.6f} | {fmt(row['mrr_found'])} | "
            f"{row['mrr_found_delta']:+.6f} | 7→{row['found']} |"
        )
    add("")
    add("Per-instance ranks (dash = miss):")
    add("")
    add("| qid | no-name | baseline | doc1 | signature | name-stem | path | codegraph |")
    add("|---|---|---:|---:|---:|---:|---:|---:|")
    for r in records:
        qid = r["qid"]
        gold = r["gold"]["path"]
        cr = cg[qid]["ranked"]
        crank = cr.index(gold) + 1 if gold in cr else None
        add(
            f"| `{qid}` | {yn(manifest['instances'][qid]['no_name_hint'])} | {r['gold_rank'] or '—'} | "
            f"{channel_rank(r, 'doc1')} | {channel_rank(r, 'signature')} | {channel_rank(r, 'name_stem')} | {channel_rank(r, 'path_tokens')} | {crank or '—'} |"
        )
    add("")
    add("Path-token gains are concentrated in the no-name view, but the named subset regresses:")
    add("")
    add("| subset | n | baseline MRR | doc1 MRR | path MRR |")
    add("|---|---:|---:|---:|---:|")
    for no_name, label in ((False, "name/path hint present"), (True, "no-name")):
        subset = [r for r in records if manifest["instances"][r["qid"]]["no_name_hint"] == no_name]

        def subset_mrr(channel: str, rows: list[dict]) -> float:
            vals = [
                (1 / r["gold_rank"] if r["gold_rank"] else 0.0)
                if channel == "baseline"
                else r["channels"][channel]["reciprocal_rank"]
                for r in rows
            ]
            return sum(vals) / len(vals)

        add(
            f"| {label} | {len(subset)} | {fmt(subset_mrr('baseline', subset))} | {fmt(subset_mrr('doc1', subset))} | {fmt(subset_mrr('path_tokens', subset))} |"
        )
    add("")

    add("### Cost in the same measurement")
    add("")
    add("| channel | artifact before→after, standalone | Δ bytes | rerank median ms | p95 ms | max ms | model tokens |")
    add("|---|---:|---:|---:|---:|---:|---:|")
    for channel in ("doc1", "signature", "name_stem", "path_tokens"):
        a = artifacts["channels"][channel]
        t = proto["timing"][channel]
        add(
            f"| `{channel}` | 729,088→{a['artifact_after']:,} | +{a['delta_bytes']:,} | "
            f"{t['median_ms']:.6f} | {t['p95_ms']:.6f} | {t['max_ms']:.6f} | 0 |"
        )
    add("")
    add(
        "Timing covers 2,400 in-process reranks per channel over already-loaded top-10 strings; it excludes "
        "CLI, source parsing, and SQLite query time. The path query-time view is **729,088→729,088 B (+0 B)** "
        "because it reuses paths already in KYC. Doc1 cannot honestly use that accounting: its required text "
        "is new, so its prototype artifact is **729,088→745,472 B (+16,384 B)**."
    )
    add("")

    add("## 5. Measured decisions")
    add("")
    add("### Doc1 — REJECTED")
    add("")
    add("```text")
    add("DECISION: do not develop the first-docstring-line channel for K-2")
    add(
        "GOOD  28.00 — +16,384 B retains both MENANG cells; found stays 7/7; flask-4045 improves 7→2 and xarray-3364 7→6; 0 model tokens"
    )
    add(
        "BAD   86.00 — MRR@10 −0.058532 and MRR|found −0.100340; 3 found golds fall, only 2 rise; 4/4 low-ranked golds have equal/stronger doc1 outrankers"
    )
    add("Net   −58.00")
    add("Evidence: results/prototype.json; results/channels.json; results/evidence.json")
    add("Reversible: yes — no product change was made")
    add("```")
    add("")
    add(
        "Signature and name-stem are also rejected on ranking: MRR@10 **0.220238 / 0.209127**, MRR|found "
        "**0.377551 / 0.358503**. Signature also misses the 5 ms median cost kill at **7.581240 ms**."
    )
    add("")
    add("### Path-token control — NEXT VALIDATION ONLY, not a build decision")
    add("")
    add("```text")
    add(
        "DECISION: carry existing-path reranking forward as a hypothesis for a separately scoped validation, not into src"
    )
    add(
        "GOOD  70.00 — MRR@10 +0.066468; MRR|found +0.113946; 0 new source bytes; both artifact wins retained; 0.244899 ms median; 0 model tokens"
    )
    add(
        "BAD   48.00 — three rank-1 golds fall to rank 2; name-hint subset MRR 0.472222→0.333333; selected n=12, aggressive fixed rule, no significance or full-sample evidence"
    )
    add("Net   +22.00")
    add("Evidence: results/prototype.json per-instance and subset rows; results/channels.json")
    add("Reversible: yes — scratch only")
    add("```")
    add("")
    add(
        "This margin authorizes research only. It does not close K-2, does not authorize `src/`, and does not "
        "turn a control into new evidence. Codegraph's own query path supports the more complex explanation: "
        "BM25 weights name 20 / qualified name 5 / docstring 1 / signature 2, then adds kind, path-relevance, "
        "and name-match bonuses (`codegraph .../queries.js:1492-1500` and `:1297-1318`)."
    )
    add("")

    add("## 6. What this does NOT show")
    add("")
    for text in (
        "It does not show that docstrings never help, or that the pooled KYC/codegraph gap is caused by path scoring. Twelve selected instances are descriptive and rank-gap unrepresentative.",
        "It does not prove codegraph used any listed docstring/signature term on any listed rank. The source-derived table proves evidence availability; codegraph source inspection proves its channels and scoring stack, not per-hit attribution.",
        "It does not measure candidate generation or improve recall. Every prototype candidate set is fixed to the raw KYC top-10; misses stay misses by design (LEDGER L-022 truncation warning respected).",
        "It is not an integrated KYC implementation. The rank rule is offline, and byte deltas are exact for the measured standalone contentless-FTS prototype shape, not a prediction of a future integrated-column layout.",
        "Latency is only in-process rerank cost over loaded text, not end-to-end query latency. No CLI/SQLite/source-parse delta is claimed.",
        "The L1 doc1/signature byte cost is measured on only 4 accepted Python files in the docs-heavy run-11 corpus. It is not an L2/L3 or non-Python scaling estimate.",
        "No significance, Holm, Cliff, power, CLOSED-WON, or pooled 0.4399/0.6502 recomputation is claimed. No threshold was changed and no full-36 run was performed.",
    ):
        add(f"- {text}")
    add("")

    add("## 7. Research depth and verification")
    add("")
    add(
        "Rubric: 8 decision areas, full = 1, partial = 0.5. Six full and two partial give **7.0/8 = 87.5%**; "
        "this is rubric depth, not repository coverage."
    )
    add("")
    add("| area | depth | evidence / boundary |")
    add("|---|---|---|")
    for area, depth, note in (
        ("sample and raw integrity", "full", "12 qids, raw and manifest hashes"),
        ("gold docstring/signature evidence", "full", "12/12 AST records"),
        ("existing KYC name/path evidence", "full", "per-instance token sets plus FTS schema"),
        ("outranker kind/name/path", "full", "every above-gold file on 4 low-ranked found instances"),
        ("codegraph per-rank mechanism", "partial", "schema/query source inspected; no codegraph per-hit trace"),
        ("independent channel bytes", "full", "4 channels × 2 identical store builds"),
        ("prototype ranking and subset effects", "full", "4 channels, 12 instances, repeated identical rankings"),
        ("latency/token cost", "partial", "2,400 reranks/channel, in-process only; 0 model tokens"),
    ):
        add(f"| {area} | {depth} | {note} |")
    add("")
    add(
        "Adoption is separate: **4/4 candidate channels measured and prototyped in scratch; 0/4 adopted into "
        "product code**. Focused tests: **7 passed** (RED first: import failure exit 2 because modules were "
        "absent; behavioral failures were then fixed; final GREEN exit 0). `ruff check scratch/l1-ranking` "
        "and `ruff format --check scratch/l1-ranking` both pass. Two consecutive prototype executions have "
        "identical channel scores and per-instance rankings; each artifact channel's two builds are identical "
        "in bytes and sha256."
    )
    add("")
    add("### Reproduce")
    add("")
    add("```bash")
    add("cd /root/know-your-context")
    add(".venv/bin/python -m pytest -q scratch/l1-ranking/test_k2.py")
    add(".venv/bin/python -W ignore::SyntaxWarning scratch/l1-ranking/proto.py")
    add(".venv/bin/python scratch/l1-ranking/artifacts.py")
    add(".venv/bin/python scratch/l1-ranking/render.py")
    add(".venv/bin/ruff check scratch/l1-ranking")
    add(".venv/bin/ruff format --check scratch/l1-ranking")
    add("```")
    add("")
    add(
        "Raw outputs: `scratch/l1-ranking/results/evidence.json`, `channels.json`, `prototype.json`; "
        "pre-registration and decision: `PREREGISTRATION.md`, `PLAN.md`. Instrument hashes:"
    )
    add("")
    for name in ("evidence.py", "proto.py", "artifacts.py", "test_k2.py", "render.py"):
        add(f"- `{name}`: `{sha(HERE / name)}`")
    add("")
    OUT.write_text("\n".join(lines) + "\n")
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes, {len(lines)} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
