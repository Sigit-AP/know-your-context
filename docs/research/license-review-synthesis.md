# License review synthesis — groups A, B, and C

**Groups covered:** Group A, Group B, and Group C

**Disposition: BLOCKED / REVIEW_REQUIRED.** This is an evidence-based eligibility matrix, not legal approval. No source is eligible for corpus allocation, copying, redistribution, or benchmarking until an identified owner/legal reviewer records an explicit decision for the exact scope being used. No such decision is present in groups A–C.

## Fail-closed decision rule

`ELIGIBLE` is permitted only when the evidence row identifies the exact artifact/file scope **and** contains an explicit owner/legal approval (reviewer, decision, and date or durable approval reference). A license label, a repository root license, an upstream claim, or a later change license is not an approval. Missing, ambiguous, mixed, or component-level evidence is `REVIEW_REQUIRED` or `BLOCKED`; it must never be promoted by synthesis.

- **BLOCKED:** the requested material or provenance/license evidence is absent or cannot be scoped from the audited repository.
- **REVIEW_REQUIRED:** evidence exists, but scope, obligations, component boundaries, or owner/legal approval remain unresolved.
- **ELIGIBLE:** not assigned in this synthesis; it requires the explicit decision described above.

## Consolidated eligibility matrix

| Group | Source / scope | Pinned evidence | License evidence and risk | Disposition | What must be recorded before eligibility |
|---|---|---|---|---|---|
| A | Graphify — requested `src/graphify/` | Group A audited `HEAD` `4064f32e9e79abe3ca0e9195f4373511894faf60`; path absent | Root `LICENSE`/`NOTICE` are repository-level only. `NOTICE` asserts a from-scratch reimplementation and `Apache-2.0 OR MIT` for the pinned Graphify package, but no component artifact is present to verify. | **BLOCKED** | Owner/legal decision on whether this is comparison/reference material or redistributed material, plus exact upstream artifact and notice scope. |
| A | CodeGraph — requested `src/codegraph/` | Same audited `HEAD`; path absent | No committed source, license, or notice evidence; provenance cannot be classified. | **BLOCKED** | Owner/legal decision and exact source/artifact provenance and license evidence. |
| A | Headroom — requested `src/headroom/` | Same audited `HEAD`; path absent | No committed source, license, or notice evidence; provenance cannot be classified. | **BLOCKED** | Owner/legal decision and exact source/artifact provenance and license evidence. |
| B | `pm-skills` repository | `main` `07b34f64ee828df08953f505b7f747aef85ae7c6`; `/root/src/pm-skills` | `LICENSE` present (MIT; SHA-256 `a2c922f9b81b4f40347ddfa79c38eda0f1278b5a6d108bd4099b4da254c774ee`). Evidence is limited to the repository and does not approve files outside it. | **REVIEW_REQUIRED** | Owner/legal decision for the selected files, attribution/notice and derivative/redistribution scope. |
| B | RTK root CLI — root scope only | `develop` `f16becacd2f40616839333b3e0e281e40a0bc823`; `/root/src/rtk` | Root `LICENSE` is Apache-2.0 (SHA-256 `33f694a31d9f9df2f7d10c3d9cdb032bae4f1dae06`). Root license does not approve components under separate licenses or a combined distribution. | **REVIEW_REQUIRED** | Owner/legal decision confirming exact root-only files and whether combined use pulls in restricted components. |
| B | RTK `engine` component | Same RTK commit | `engine/LICENSE` is Business Source License 1.1 (SHA-256 `4e3d24d5ae066274a03b82b400b31ad057628c40911cd08aa5a19ff31787dc98`); licensed work `rtk-engine`, change date `2030-09-09`, change license Apache-2.0. Current BSL restrictions apply; later change license does not remove them. | **REVIEW_REQUIRED** | Owner/legal decision for the exact use, including BSL production-use/third-party service restrictions and notice obligations. |
| B | RTK `proxy` component | Same RTK commit | `proxy/LICENSE` is Business Source License 1.1 (SHA-256 `b77ec08c3c0d11672f7d10c3d9cdb032bae4f1dae06b24ed674a486804be40ef`); licensed work `rtk-proxy`, change date `2030-09-09`, change license Apache-2.0. Current BSL restrictions apply; later change license does not remove them. | **REVIEW_REQUIRED** | Owner/legal decision for the exact use, including BSL production-use/third-party service restrictions and notice obligations. |
| C | `skills` repository — selected files | `49dd158d1076134a641b33efb035946536778336`; `/root/src/skills` | `LICENSE` present; README and per-category README evidence. Scope of selected files, generated content, and third-party material is unresolved. | **REVIEW_REQUIRED** | Owner/legal decision confirming scope, attribution/notice obligations, and exclusions. |
| C | `superpowers` repository — selected files | `bb92a77741419a4ab5f06e711a283343f1ada0c3`; `/root/src/superpowers` | `LICENSE` present; README and documentation/test README evidence. Scope, attribution/notice obligations, and exclusions for selected material are unresolved. | **REVIEW_REQUIRED** | Owner/legal decision confirming scope, attribution/notice obligations, and exclusions. |

## Operational gate

Until every proposed source row has the required explicit decision, none may be admitted, copied, redistributed, or benchmarked. Group reports document evidence only; they do not constitute owner/legal decisions. Benchmark status therefore remains **BELUM TERUKUR** for these sources.

## Source reports

- `license-review-group-a.md` — absent component paths and repository-level license evidence.
- `license-review-group-b.md` — `pm-skills` and RTK component license evidence, including BSL files.
- `license-review-group-c.md` — `skills` and `superpowers` evidence and unresolved owner decisions.
