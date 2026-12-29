# Surplus cost per request — two setups, same model

**Model held constant:** `deepseek-v4.1-flash-1017`.
**Setup A:** custom provider, `base_url = https://api.surplusintelligence.ai/v1`, key `SPK_P1`.
**Setup B:** Hermes surplus router, `base_url = http://127.0.0.1:8795/v1`, alias token.
**Unit:** `buyer_cost_micro` as returned by the API (1 µ = $0.000001). Raw rows:
`/root/.hermes/cache/scratch/cost-experiment.json`; scripts `cost_experiment.py`, `cost_analyse.py`,
`cost_floor_probe.py`.

## Measured — 12 distinct documents, cold then warm, paired per path

| | direct | router |
|---|---|---|
| cold cost / request | **48.00 µ** | **48.00 µ** |
| warm cost / request (mean incl. misses) | 6.75 µ | 6.67 µ |
| cost on a cache **hit** | **3.00 µ** | **3.00 µ** |
| reduction on a hit | **93.75 %** | **93.75 %** |
| expected reduction (hit-rate weighted) | **85.91 %** | **86.11 %** |
| cache hit probability | **11/12 = 0.917** (Wilson 95 %: 0.646–0.985) | same |
| cost / 1,000 requests | $0.04792 → **$0.00675** | $0.04800 → $0.00667 |

**The two setups are cost-identical.** Cold cost was 48 µ on every document on both paths; the
router adds no billing overhead and no measurable latency (cold 6.47 s vs 6.61 s, inside noise).
A cache miss costs full price (48 µ), so the honest headline is the weighted 85.9 %, not 93.75 %.

## Cost shape (measured separately)

| prompt tokens | cost µ |
|---|---|
| 123 | 1 |
| 310 | 2 |
| 683 | 5 |
| 1,315 | 10 |
| 2,561 | 19 |
| 5,059 | 38 |
| 7,559 | 57 |
| 10,059 | 75 |

Linear at ≈ **7.5 µ per 1,000 prompt tokens**. A 49-token request billed `0 µ`: below roughly
100 tokens the charge rounds to zero.

## Cache behaviour

- **Prefix-based, chunked at 6,144 tokens**: a 6,154-token prompt reported `cached_tokens = 6144`.
  Only long, stable prefixes get discounted; a 500-token prompt has nothing to give away.
- **Not guaranteed on an exact repeat**: 1 of 12 byte-identical repeats missed on *both* paths.
  The mechanism is provider-side and keyed on content, not on which setup called it.
- **A first attempt at this measurement was wrong** and is recorded here: the documents shared a
  ~6,100-token identical prefix, so "cold" calls were cache hits and the router path inherited the
  direct path's warmth. The nonce now sits at the **start** of each document and differs per path.

## Second lever, not requested but larger than it looks

Because cost is linear in prompt tokens, trimming a prompt by X % cuts cost by X % **before** any
cache effect, and the two compose: a cached 6,154-token call costs 3 µ, a cached 3,000-token call
would cost ~1.5 µ. For agent traffic the stable system prefix is the part that gets cached; the
growing conversation tail is what keeps costing full price.

## What is still unknown

- **Cache TTL** — how long a prefix stays warm. Not measured; needs a time-separated probe.
- **Per-key vs global cache scope** — cannot be separated here, both paths used `SPK_P1`.
- **Router model-routing risk** — if the alias resolves to the preferred primary (`kimi-k3`,
  measured 205 µ uncached) instead of the pinned model, cost rises ~4.3× against 48 µ at similar
  prompt size. Pinning the model name is what keeps B at parity; that must not be left implicit.
