# Canonical gate status/exit contract

**Scope:** canonical verifier result consumption by allocation and loop control.  
**Rule:** a verifier's machine-readable status and process exit code are one
contract; consumers must not interpret either field in isolation.

## Normative contract

A canonical verifier result is **PASS** only when both conditions hold:

```text
status == "PASS"  AND  process_exit_code == 0
```

Every other combination is non-passing and must be treated as a gate failure:

| Verifier status | Exit code | Consumer decision |
|---|---:|---|
| `PASS` | `0` | pass; allocation/controller may proceed |
| `PASS` | non-zero | invalid/mismatch; block |
| `FAIL` | `0` | invalid/mismatch; block |
| `FAIL` | non-zero | fail; block |
| `BLOCKED` | any | blocked; block |
| missing/unrecognized | any | invalid; block |

A diagnostic verifier may legitimately return exit `0` while reporting
`FAIL`, but that is **not** a passing gate.  The result is a diagnostic artifact
only until a verifier with the canonical status/exit contract produces
`PASS`/`0`.

## Allocation and dispatch rule

`FAIL`, `BLOCKED`, invalid, missing, or status/exit-mismatched results are hard
stops.  They must prevent both:

1. allocation or materialization of a corpus/generation; and
2. controller or next-wave dispatch.

No consumer may coerce `FAIL` to `PASS` because the process exited `0`, use a
previous passing row, allocate a partial result, or dispatch recovery as if the
failed gate passed.  Recovery is a separate explicitly recorded action.

## Current evidence preserved (not a pass claim)

The canonical inventory verifier was run twice on 2026-11-23 UTC with:

```bash
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate
```

Both observed runs returned process exit `0`, empty stderr, and machine-readable
 top-level `status: FAIL` for seven sources.  This is the `FAIL`/`0` mismatch
shown above, not evidence of an admitted inventory.  The recorded eligibility
decision was **none**; no allocation or benchmark was authorized.  The raw
per-source findings remain in `docs/research/canonical-inventory-next-wave.md`.

## Independent contract-test expectations

`tests/competitive/test_canonical_gate_contract.py` tests this boundary without
changing the verifier, allocator, or controller implementation.  It must prove
that:

- only `PASS` with exit `0` is admissible;
- every mismatch and every `FAIL`/`BLOCKED` result is rejected; and
- a blocked result cannot materialize an allocation or dispatch the next wave.

The test is intentionally able to represent the observed diagnostic
`FAIL`/`0` result, so a future change cannot silently turn diagnostic success
into allocation authority.
