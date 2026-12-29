# Headroom path-scoped internal-ingestion report

## Pinned source and integrity

- Source: `/root/src/headroom`
- Pinned HEAD: `df11f2749862a0090db11f7fca3e7dc42a75b612` (`df11f27`)
- Worktree: clean at review time
- Tracked files: 2,641
- NUL-delimited tracked-path listing SHA-256: `9bfb52f8e80ceb39a194b3ba52ea2d87785411c48ac60b40650522c86acc3a19`
- Root `LICENSE` SHA-256: `f14dd440c8e3152b4d4d324615de8251ddb011dc81f484daad0b6902093539cc`
- Root `NOTICE` SHA-256: `88dc0f4a90a8742dcdd1c61e19050b73a9dba7e45ec9ac41a62ba0ae005aa6aa`
- Nested `plugins/headroom-oauth2/LICENSE` SHA-256: `dfa3dd92e0891b331d57e9e36a671642077da67619d2154a88ec80c8cc5daca4`

## Observed license scopes

The root `LICENSE` is Apache-2.0 and grants reproduction, use and derivative works subject to its conditions. `NOTICE` identifies Headroom attribution and third-party MIT, BSD-3-Clause and Apache-2.0 components. It specifically warns that some pretrained sentence-transformer models may have additional training-data restrictions. The OAuth2 plugin has an explicit Apache-2.0 SPDX declaration. The dashboard assets are separately identified in `NOTICE`: Tailwind CSS and Alpine.js are MIT; Tailwind also carries MIT notices in the tracked file.

This review covers the actual `/root/src/headroom` tree, not the previously mis-audited KYC source path. The existing user authorization in `docs/plans/FINISH-COORDINATOR.md` covers reversible internal benchmarking and public sources. That authorization is used as an operational basis only; this report is not legal advice, approval, or a fabricated signature.

## Include rules

1. **Eligible (`eligible_internal_ingestion`)**: tracked repository-authored source, tests, benchmarks, documentation, scripts, configuration, and plugin files under the repository Apache-2.0 scope, including `headroom/**`, `crates/**`, `plugins/headroom-oauth2/**`, `tests/**`, `benchmarks/**`, `docs/**`, `wiki/**`, `scripts/**`, `deploy/**`, `e2e/**`, and the explicitly named root project files. Use only for internal ingestion; preserve attribution and do not redistribute corpus contents.
2. **Eligible exception**: `headroom/dashboard/static/tailwind.min.js` and `headroom/dashboard/static/alpine.min.js` may be used as internal implementation/test inputs because `NOTICE` gives exact MIT component evidence. Preserve their notices. This exception does not extend to model or dataset content.
3. Eligibility requires the path to be tracked at the pinned HEAD and the content to have repository-authored or exact permissive-license evidence. Repository ownership alone is not a blanket gate or grant.

## Explicit exclusions

- `headroom/evals/datasets.py` and dataset/content paths it names or loads: the file states CC-BY-NC-SA-4.0 (non-commercial), so it is excluded rather than treated as Apache-2.0.
- `sbom/**`, `Cargo.lock`, `uv.lock`, `docs/bun.lock`, dependency/package caches, and downloaded artifacts: these are metadata or dependency surfaces, not grants; the SBOM records `Proprietary`, `UNKNOWN`, and `NOASSERTION` entries.
- Generated outputs, release-generated changelog sections, generated reports, benchmark result outputs, and paths explicitly marked auto-generated: generated provenance is not a license grant and may include third-party or run-specific material.
- Any nested `vendor/**`, `vendored/**`, or third-party scope without exact permissive notice evidence. The two dashboard assets above are the only reviewed exception.
- Proprietary, non-commercial, `UNKNOWN`, `NOASSERTION`, model-training-data, credentials, telemetry, user-data, and secrets scopes.

Exclusions override broad includes. Uncertain scopes are excluded explicitly, not silently approved and not allowed to stall unrelated permissively evidenced files. All products must receive identical selected bytes per level; do not replace excluded data with invented padding.

The machine-readable rule set, evidence, HEAD, and hashes are in `headroom-eligibility.json`. Recompute the pinned HEAD, tracked-list hash, and license hashes before reuse.
