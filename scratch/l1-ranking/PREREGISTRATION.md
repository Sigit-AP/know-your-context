# K-2 prototype pre-registration — found but low-ranked

Written 2026-12-07T03:12:00Z before any new evidence-channel, byte-cost, latency, or prototype-score measurement. This is a throwaway research instrument, not a product change.

## Objective and hypothesis

Determine whether KYC's found-gold files lack issue terms that codegraph can see in docstrings/signatures, then test the cheapest isolated channel without changing candidate generation.

Hypothesis: on KYC-found instances, the gold file has issue-term evidence in docstrings or signatures that is absent from KYC's existing symbol-name/path surface, and adding only the first docstring line improves MRR@10 while retaining both artifact wins.

## Fixed scope

- The 12 pre-registered SWE-bench run-1 instances whose qid starts with `pallets__flask`, `psf__requests`, `mwaskom__seaborn`, or `pydata__xarray`.
- The primary research subset is the instances in those 12 where the run-1 KYC raw top-10 contains the derived gold file. Exploratory raw-row inspection before this file found 7/12; channel scores have not been run.
- Baseline rankings are the existing raw run-1 rows, not a fresh 36-instance run. Codegraph comparisons are descriptive on the same 12; no statistical win claim is licensed.
- Prototype reranks only files already in KYC's top-10. It cannot add a file or change recall@10. This deliberately isolates K-2 from K-1.
- Query text is the same 512-character prefix used by run 1.
- Only `scratch/l1-ranking/**` and the final `docs/institutional/k2-ranking-research.md` may be written. No `src/`, threshold, commit, or full-sample run.

## Evidence definitions fixed before extraction

Tokenization is case-folded Unicode-aware ASCII identifier/word tokenization. Snake/camel identifiers are split into components. Stop words, traceback/file-noise tokens, tokens shorter than 3 characters, and pure numerals are excluded. A channel hit requires an exact normalized token shared by the issue prefix and that channel; substring-only matches do not count.

For every KYC-found instance, record:

1. gold rank and every file above it;
2. one highest-overlap symbol per outranking file and for gold (`kind`, `name`, `path`, shared issue tokens), obtained by AST inspection rather than inferred from the filename;
3. issue-term hits in all gold docstrings, first docstring lines, and gold signatures;
4. issue terms present in gold symbol names but absent from gold docstrings/signatures (`symbol_name_only`);
5. issue terms in gold path components (`path_tokens`).

Signature matching is reported both including the declared symbol name and with that name removed. This prevents the function/class name already available to KYC from being mislabeled as new signature evidence.

## Channels measured separately

- `doc1`: only the first physical line of each module/class/function docstring.
- `signature`: only declaration headers, with a second view that removes declared names.
- `name_stem`: symbol names split into stems; this is a zero-new-evidence control because KYC already stores names.
- `path_tokens`: path components split into tokens; this is a zero-new-evidence control because KYC already stores paths.

Each channel gets its own fresh copy of the exact run-11 KYC store and its own contentless FTS5 table followed by `VACUUM`. No pooled byte number substitutes for the four separate deltas. Name/path channels additionally report 0 new source bytes and 0 new storage bytes when implemented as a query-time view over existing fields; the separate FTS copy is the pessimistic standalone-index cost.

## Decision and kill criteria

- **Artifact kill:** reject immediately if the measured store is not strictly below graphify 773,363 B **and** codegraph 905,445 B. A MENANG→SETARA transition is also a regression to report, even when still below codegraph.
- **Ranking kill:** reject a channel for K-2 if MRR@10 does not improve on the fixed 12-instance scope, if MRR|found does not improve on the fixed found subset, or if any found gold falls out of top-10.
- **Evidence kill:** do not prototype a new text channel if no gold has an issue-term hit in that channel after removing evidence already present in symbol names/paths.
- **Cost kill:** reject if median query-side rerank latency exceeds 5 ms/query on this small-tree prototype, or if it requires model tokens. Token cost must be 0 by construction.
- **Decision rule:** no development recommendation unless GOOD > BAD by more than 10 points under LEVEL-LOOP-V4 §5. Scores are assigned after Step-1 evidence but before channel measurements; final measured scores replace the provisional prototype scores and are labeled separately.

## Required outputs / DoD

1. `results/evidence.json`: per-instance evidence and outranker records for all 12, with the 7-instance found subset explicitly identified.
2. `results/channels.json`: four independent measured byte deltas and both per-opponent artifact cells.
3. `results/prototype.json`: before/after MRR@10 and MRR|found, per-instance ranks, byte-exact artifact delta, measured rerank latency distribution, and 0 model tokens.
4. Focused tests demonstrate deterministic tokenization, no candidate-set expansion, rank movement on positive evidence, and unchanged ranking on no evidence. RED output is captured before implementation, GREEN after.
5. Final report includes research-depth rubric, primary-source file:line citations, raw hashes/commands, and an explicit **what this does NOT show** section.

## Risks and controls

- **AST view differs from codegraph extraction:** label this as source-derived evidence available to codegraph, not proof that codegraph used a particular term for a particular rank.
- **Small, selected repositories:** descriptive only; no full-36 generalization and no significance claim.
- **Reranker optimism from gold-only evaluation:** score every file in the existing top-10 and preserve deterministic baseline-order tie breaks.
- **Byte accounting trick:** all prototype channel bytes are added to the measured KYC store; no required sidecar is excluded.
- **Latency noise:** run repeated in-process rerank trials, report median/min/max; do not compare against historical cross-window CLI latency.
