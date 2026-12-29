# Superpowers — the evidence loop

Superpowers answers one question: **how do we know it works?** The answer is
never a memory, a summary, or an agent's self-report. It is a command that was
run after the change, with its exit code.

## The order is fixed

1. **Reproduce.** Before editing, run the check that fails *now*. Record the
   exact command and the exact error text. A fix without a reproduction is a
   guess that happens to compile.
2. **Diagnose the cause.** Name the file and the line. "The ingest is slow" is
   a symptom; "per-edge `WHERE NOT EXISTS` probe, ~181 µs × 2,607 edges" is a
   diagnosis, and only the second one tells you what to change.
3. **Fix the cause, minimally.** One cause per diff. Two causes in one diff
   means a failure cannot be attributed.
4. **Verify.** Re-run the failing check *and* the neighbouring suite. Quote
   counts and exit codes: `47 passed, exit 0`.
5. **Review.** Ask what this change could break that no test covers, then say
   it out loud.

## Fail-closed verification

A verifier that finds no evidence reports failure, not "probably fine". The
correct output when artifacts are missing is `INVALID / evidence absent`, with a
list of what would have to exist. A verifier that guesses from prose is worse
than no verifier, because it manufactures confidence.

**Sequence matters:** verification runs *after* the artifact exists. A verifier
dispatched alongside its producer writes a correct-at-the-time verdict that is
stale minutes later. In this repository that mistake produced five stale
verification documents (run5 through run9) before it was fixed as a process rule.

## Evidence has a shape

For a benchmark claim: raw rows, a manifest, digests, a stated sample size, and
a classification (`VALID` / `INVALID`). For a code claim: the test command, the
count, the exit code. For a migration claim: forward, rollback, and round-trip.

If the evidence shape is not stated up front, the result will be argued about
after the fact.

## Absence of failure is not success

A gate that ran on zero samples did not pass; it did not run. Read the sample
count before reading the verdict. Two real cases here: a normalisation "passing"
at three calibration samples when the rule required nine, and a contamination
flag that reported `clean=true` for both contaminated attempts because its check
was a three-string blocklist.

## Between-run comparability

Measurements from different windows are not comparable unless normalised. The
honest response to a 1.6× host swing is to refuse the comparison or normalise
against a pinned control, never to compare the raw numbers and pick the
flattering one.