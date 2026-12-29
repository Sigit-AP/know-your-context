# Level loop v4 — the plan, embedded as authority

> **Status: BINDING.** This file replaces any earlier loop document. When this
> file and my own judgement disagree, this file wins. When this file is silent,
> I do not invent — I ask.

## §0. The plan (verbatim, from the user)

> "dari hasil level 1 sampai level 6 itu saya buat untuk stresstest 1 produk kita
> 2 kompetitor dengan tujuan produk kita menjadi pemenang di masing2 level dengan
> ciri tau kelemahan+kekurangan+efek negatif yg menjadi minus lalu lakukan langkah
> peningkatan: riset-rencana planning-penggambaran prototype-bagian development
> dari build dan lainnya-bagian review+cek kualitas = hasil akhir apa jika masih
> terdapat efek negatif apapun itu ambil pelajaran knp bisa terjadi dan apa
> sebab-akibat dan pertanyaan kenapa, jadikan pelajaran untuk menjadi
> wawasan+ilmu seperti profesional level lalu improve+tingkatkan dari hasil akhir
> itu yg masih minus untuk menjadi lebih baik dan menang dari 2 produk kompetitor
> dengan mengambil hasil akhir yg minus lalu menjadi materi lanjutan dari langkah
> peningkatan yg diatas sebelumnya lalu hasilnya itu apa sudah menjadi lebih baik
> dan menang dari 2 kompetitor itu jika belum karena hasil masih minus lakukan
> lagi langkah peningkatan sampai 1 level tertutup dengan hasil finish produk kita
> menjadi pemenang+terbaik dari 2 kompetitor lalu naik ke level 2 sampai hasil
> finish 100% ... sampai level 6 terakhir"
>
> "pastikan mengikuti arahan saya agar kamu tidak mengerjakannya lompat2 karena
> hambatan apapun itu ... yg tidak selesai 100% per level"
>
> "setiap ada hambatan kamu ambil pelajaran menjadi materi yg harus di riset dulu
> agar tau akar masalah dan kesalahan dimana"
>
> "setiap mengambil keputusan lakukan brainstroming+mengukur baik berserta
> buruknya ... cari tau dan riset sampai kebaikan di atas keburukan agar semua
> efek positif bisa kamu ambil dan menekan efek negatif"

## §1. Authority order

1. **This document** — the plan.
2. A recorded user instruction that overrides it (with date and quote).
3. Existing repository contracts (`AGENTS.md`, `docs/frameworks/*`).
4. My judgement. Lowest authority. Never a reason to change the plan.

If I want to do something this document does not describe, I **stop and ask**.
Improvisation is a defect, not initiative.

## §2. Level sequence — no skipping, ever

```
L1 → must be CLOSED-WON → then L2 → ... → L6
```

- A level may **not** begin while any earlier level is not CLOSED-WON.
- Measuring a later level early is a **protocol violation**, recorded as such,
  and its numbers do **not** count toward progress.
- There is no "we had time so we measured L2" exception. That is exactly the
  jumping the plan forbids.

### Definition of CLOSED-WON (all ten must hold)

| # | Condition | How it is proven |
|---|---|---|
| 1 | KYC ahead of **both** opponents on the level's primary metric | point estimate + CI |
| 2 | The lead is statistically real | paired Wilcoxon, Holm-corrected, `p < alpha` |
| 3 | The lead is large enough to matter | \|Cliff's delta\| ≥ 0.147 |
| 4 | Sample is sufficient | `power_note` = ADEQUATE |
| 5 | No open minus in the level's ledger | ledger scan |
| 6 | Artifact/engineering cells not regressed | byte counts vs baseline |
| 7 | All institutional test suites pass | `make quality` below |
| 8 | Reproducible | pinned corpus + instrument + raw rows |
| 9 | Independent verification finds zero divergence | verifier rerun |
| 10 | No threshold was lowered to achieve any of the above | diff of threshold files |

If any of the ten fails, the level is **open**. Not "mostly done". Not "90%".
Open.

## §3. The improvement cycle (runs inside a level, repeats until CLOSED-WON)

| Step | Name | Output | Cannot proceed without |
|---|---|---|---|
| 1 | **Riset** | Root cause with mechanism; prior art; the measured facts | A named cause traced to file:line or a raw number |
| 2 | **Rencana planning** | Hypothesis, DoD with commands, kill criterion, decision score (§5) | Kill criterion declared **before** measuring |
| 3 | **Prototype** | Smallest artifact that tests the hypothesis | Throwaway or promotable — never half-merged |
| 4 | **Development / build** | The change + its tests | RED→GREEN quoted |
| 5 | **Review + quality check** | Full institutional suites + engineering gates | All green, counts quoted |
| 6 | **Hasil akhir + pelajaran** | Did the minus close? Why / why not? | A ledger entry with cause→rule |

Then **re-measure**. If the minus closed: next minus, or close the level.
If not: back to step 1 with the new evidence — not a repeat of the same lever.

### Quality check (§3 step 5) — the exact gate set

```bash
# institutional suites — this is the quality check, not optional
.venv/bin/pytest -q bench/institutional/ tests/test_institutional_*.py
.venv/bin/python bench/institutional/repobench.py --render-only
# engineering gates
.venv/bin/pytest -q tests/
.venv/bin/ruff check src tests tools bench
.venv/bin/pyright src
```

A claim of "improved" that did not run these is not a claim.

## §4. Blocker-resolution mechanism (same five steps, different subject)

Triggers: a **BLOCKED** admission, a **REFUSED** gate, an **UNSUPPORTED**
product, a **WONTFIX** constraint, or any result that stops the cycle.

The blocker is treated as a minus and runs the **identical** cycle:

| Step | Applied to a blocker |
|---|---|
| 1 Riset | What exactly refuses, with the verbatim message; which constraint class is it — hardware, product ceiling, licence, missing data, statistical power |
| 2 Rencana | The smallest change that lifts it; the decision score (§5); the kill criterion |
| 3 Prototype | Prove the lift is possible before committing to it |
| 4 Development | Implement if the prototype holds |
| 5 Review + quality | Full institutional suites + the gate that refused, now passing |
| 6 Pelajaran | Ledger entry: why it blocked, what lifts it, what it costs |

### Blocker classes and who may resolve them

| Class | Example in this repo | Who decides |
|---|---|---|
| **A — my defect** | dangling edges, alphabetical fallback, tokenizer welding newlines | I resolve it. No permission needed. |
| **B — product architecture** | 256 MiB artifact ceiling blocking L3 | I prototype + score it, **user decides** |
| **C — hardware** | L3 needs 4 cores/8 GiB, host has 2/3.82 | I measure the shortfall, **user decides** |
| **D — external** | HF gated dataset (401), missing licence | I report it, **user provides** |
| **E — statistical** | sample too small to claim | I enlarge the sample or declare INDETERMINATE |

Class A is the only class where I move without asking. B–D: I do steps 1–3, then
present the decision, then wait. **Waiting is not failure; improvising is.**

### Anti-silly-loop rule

A blocker-resolution cycle may not repeat a lever already measured and rejected.
Before starting, the plan must cite the ledger entries it is built on and state
what is *different* this time. Three cycles on the same axis without a
significant movement → the axis is declared exhausted, and the level's verdict
becomes TIE or BLOCKED. No fourth attempt with a different seed.

## §5. Decision protocol — every choice is scored before it is made

No decision is taken on intuition. Each one is written down with:

```
DECISION: <one line>
GOOD (0-100): <score> — <what improves, with the numbers>
BAD  (0-100): <score> — <what worsens, with the numbers>
Net: GOOD − BAD           (must be positive with margin)
Evidence: <file:line or measured value backing both scores>
Reversible: yes/no        (irreversible + net margin < 15 → ask the user)
```

### Scoring rules

- Scores are **0.00–100.00 with two decimals**. "Feels good" is not a score.
- Each score names its evidence. An unsourced score is deleted, not averaged.
- **GOOD > BAD is required.** If GOOD and BAD are within 10 points of each
  other, the decision is **not ready**: research until the gap widens, or ask.
- A decision that trades a cell we win for a gain inside the measure's minimum
  detectable effect scores BAD high by definition (see LEDGER L-017).
- Irreversible decisions (schema version, artifact ceiling, public claims,
  commits) with a margin under 15 require the user's explicit word.

### Worked example from this project

```
DECISION: add a body-text index to close the MRR tie
GOOD  38.00 — MRR +0.0267 but Cliff 0.039, p_holm 0.408 → not significant
BAD   72.00 — artifact cell flips MENANG→KALAH (+65,536 B); Recall@10 falls
Net  −34.00 → REJECTED, and the rejection is recorded as L-017
```

## §6. What "100%" means, so it cannot be fudged

- **Level 100%** = all ten CLOSED-WON conditions. Nothing less.
- **Project 100%** = L1…L6 all CLOSED-WON, plus README current, plus full gates
  green, plus final audit, plus FINAL.md.
- A level that cannot reach CLOSED-WON is reported **open** with its blocker
  class. It is never rounded up.
- Progress is reported two ways and never merged: **levels closed** and
  **work readiness**.

## §7. Current state (see `.superpowers/finish-loop/LOOP-V4-STATE.md`)

| Level | State | Note |
|---|---|---|
| L1 | **OPEN** | retrieval TIE (MRR 0.3535 vs codegraph 0.3626); three levers measured and rejected; axis declared exhausted |
| L2 | **NOT STARTED (protocol)** | engineering matrix exists but was measured out of order → does not count |
| L3–L6 | **NOT STARTED** | gated behind L2 |

The L2 numbers already on disk are kept as evidence of a protocol violation,
not as progress.