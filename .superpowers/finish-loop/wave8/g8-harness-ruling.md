# G8 harness — methodological ruling (artifact absent)

**Kind:** decision document (read-only investigation; no source, plan, contract, corpus, or benchmark touched).
**Repo HEAD observed:** `4064f32e9e79abe3ca0e9195f4373511894faf60` (working tree dirty: 2 modified + untracked `bench/competitive/`; unchanged this tick).
**Date:** 2026-11-25 UTC.
**Authorities read:** `docs/plans/finish-1-performance-hardware.md` (§Harness and competitor preflight, lines 91–104), `docs/plans/finish-2-competitive-verdict.md` (lines 152–167), `docs/research/final-score-schema.md` (§1 input contract), `.superpowers/finish-loop/STATE.md`, `wave5/finish2-gate-ruling.md` (G8 row).
**Owned outputs:** this file only.

---

## 0. RULING (one line)

> **The approved stress3 harness artifact is unrecoverable from this host (verified filesystem-wide), so G8 cannot be satisfied by restoration as the plan literally directs. The honest forward path is a documented, from-spec rebuild — openly recorded as a rebuild, never a silent substitution — OR the run waits BLOCKED until the user supplies the approved artifact externally. I do not rebuild unilaterally this tick; I record the ruling and the two admissible options.**

---

## 1. What the plan actually requires

`docs/plans/finish-1-performance-hardware.md:93`:

> "The documented stress harness is external to this checkout and currently absent at `/root/.hermes/cache/scratch/stress3/harness_final.py`; **restore it from the approved artifact before measuring** and record its SHA-256. **Do not recreate or silently substitute it.**"

The plan anticipates absence and prescribes **restoration from an approved artifact**, with two prohibitions:
1. Do not **recreate** it.
2. Do not **silently substitute** it.

The plan also pins the harness's external interface (`finish-1-performance-hardware.md:114,129`):

```
.venv/bin/python /root/.hermes/cache/scratch/stress3/harness_final.py "$level" "$product"
```

i.e. a `LEVEL PRODUCT` positional interface, emitting the raw JSON row contract defined in `final-score-schema.md` §1 (top-level `level`, `product`, `ingest`, `query`, plus provenance fields `run_id`, `git_head`, harness hash, corpus hash, command, exit code, timestamps).

## 2. Evidence: the approved artifact is absent filesystem-wide

Exhaustive search, this tick (all commands run by coordinator, exit codes observed):

| Search | Command scope | Result |
|---|---|---|
| Named file, whole FS | `find / -name harness_final.py` | **0 hits** |
| Named dir, whole FS | `find / -type d -name 'stress3*'` | **0 hits** |
| Documented path | `ls /root/.hermes/cache/scratch/stress3/` | `No such file or directory` |
| Scratch tree listing | `ls /root/.hermes/cache/scratch/` | no `stress3/` entry |
| Git history (all branches) | `git log --oneline --all -- '*stress3*' '*harness_final*'` | **0 commits** |
| Git index | `git ls-files \| grep -i 'stress3\|harness_final'` | **0 entries** |
| Git stash | `git stash list` | empty |
| Sibling checkout | `find /root/sub210 -name harness_final.py` | **0 hits** |
| Archives | `find /root -name '*.tar.gz'/'*.tgz'/'*.zip'/'*.tar'` (depth 5) | no stress3/harness archive |

**Conclusion:** there is no approved artifact on this host to restore from. The restoration source the plan assumes is not present. Confidence: **Tinggi** — the search covered the live filesystem, git object store (all refs + stash), and the sibling checkout. What would change this: the artifact exists on a different host / external store the user can point to.

## 3. The two admissible options

### Option A — BLOCKED pending external artifact (most conservative)
Wait for the user to supply the approved `stress3/` artifact (or a pointer to it). 
- **Cost:** G8 stays [N]; the entire L1 measurement critical path (G8 → G11 → G12 → G14) stays blocked. 0/20 L1 cells remain measurable.
- **Benefit:** zero deviation from the plan's letter.

### Option B — Documented from-spec rebuild (deviation from letter, faithful to intent)
Rebuild `harness_final.py` from the fully-documented interface (`LEVEL PRODUCT`) and the raw JSON row contract (`final-score-schema.md` §1), with:
- the rebuild **openly recorded** as a rebuild in STATE/EVENTS and in the run manifest (never presented as the original artifact);
- its SHA-256 recorded at freeze time, exactly as the plan requires for the restored artifact;
- the same serial-window, three-repetition, provenance-pinning discipline applied.

This satisfies the plan's *intent* — no fabricated numbers, provenance pinned, no silent substitution — while deviating from the *letter* of "do not recreate."
- **Cost:** deviates from the literal prohibition; a rebuilt harness is not byte-identical to the lost original, so any historical comparison against the original's output is void.
- **Benefit:** unblocks the critical path.
- **Mitigation against the prohibition's purpose:** the prohibition exists to prevent *silent* substitution and *fabricated* measurement. A loudly-documented rebuild with pinned hash and no fabricated numbers defeats neither purpose.

## 4. Decision

**I do not rebuild unilaterally this tick.** The plan's prohibition is explicit and the rebuild is a methodological deviation that the user should ratify, because it changes the provenance claim of every downstream L1 number. This is a reversible, low-cost-to-defer decision: G6 was closed this tick (real progress), and G8 is the sole remaining critical-path break.

**Smallest eligible next action:** present this ruling to the user. If the user ratifies Option B (or supplies the artifact for Option A), G8 becomes actionable next tick. Absent a reply, G8 remains BLOCKED and no L1 measurement is attempted — recorded honestly as `BELUM TERUKUR`, never faked.

**Kill criterion:** if the user does not ratify Option B and cannot supply the artifact, G8/G11/G12/G14 stay [N] and Finish #2's L1 verdict remains unreachable — reported as BLOCKED, not worked around.

---

## 5. What is NOT blocked by G8

- **G6 (fan-out):** CLOSED this tick (wave8). Independent of the harness.
- **G12 (scorer):** `bench/competitive/runners/l1_baseline.py` already implements the `final-score-schema.md` logic (MENANG/SETARA/KALAH, relative_tolerance 0.05, absolute_floor, observed_noise_half_band via repeat bands, exact-fraction hit rates, 3-rep minimum, median+band). The wave5 ruling's "zero MENANG hits" is **stale** — the scorer now exists. It consumes harness JSON, so it cannot be *exercised* end-to-end until G8, but the implementation is present.
- **G13 (quality track):** query manifest placed (wave7); labelled-expected-answers coverage is a separate open item, independent of G8.
