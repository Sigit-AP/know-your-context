# License/provenance review — group B

Audit performed locally with no network, edits, benchmarks, or dependency resolution. Evidence is limited to `/root/src/pm-skills` and `/root/src/rtk` at the recorded commits.

| Source | Exact origin | Branch / HEAD | Evidence paths | Classification |
|---|---|---|---|---|
| pm-skills | `https://github.com/phuryn/pm-skills` | `main` / `07b34f64ee828df08953f505b7f747aef85ae7c6` | `LICENSE`; no `NOTICE`, `COPYING`, or other license file found | MIT — evidence present |
| RTK repository / CLI | `https://github.com/rtk-ai/rtk` | `develop` / `f16becacd2f40616839333b3e0e281e40a0bc823` | root `LICENSE`; `engine/LICENSE`; `proxy/LICENSE`; no `NOTICE` file found | Mixed; component review required |

## Evidence identifiers

- `pm-skills/LICENSE`: 1,068 bytes; SHA-256 `a2c922f9b81b4f40347ddfa79c38eda0f1278b5a6d108bd4099b4da254c774ee`; starts `MIT License`, `Copyright (c) 2026 Pawel Huryn`.
- `rtk/LICENSE`: 10,756 bytes; SHA-256 `33f694a31d9f9df3e292a9413a3cdb0113fa72698e2c719f657ff6b53165dcc4`; Apache License, Version 2.0; closing attribution identifies `Copyright 2026 RTK AI Labs`.
- `rtk/engine/LICENSE`: 4,273 bytes; SHA-256 `4e3d24d5ae066274a03b82b400b31ad057628c40911cd08aa5a19ff31787dc98`; starts `Business Source License 1.1`; Licensor `RTK AI Labs`; Licensed Work `rtk-engine`; Change Date `2030-09-09`; Change License Apache-2.0.
- `rtk/proxy/LICENSE`: 4,215 bytes; SHA-256 `b77ec08c3c0d11672f7d10c3d9cdb032bae4f1dae06b24ed674a486804be40ef`; starts `Business Source License 1.1`; Licensor `RTK AI Labs`; Licensed Work `rtk-proxy`; Change Date `2030-09-09`; Change License Apache-2.0.

## Decision

- **pm-skills: MIT evidence confirmed at the pinned HEAD.** Plugin manifests inspected in-tree also declare MIT, but this report does not infer licensing for files outside the repository evidence above.
- **RTK engine and proxy: `REVIEW_REQUIRED` (BUSL-1.1).** The licenses grant stated production use but prohibit offering the licensed work or derivatives to third parties as a paid or hosted product/service without contacting the licensor. The `2030-09-09` change date and later Apache-2.0 change license do not remove the current BSL restrictions.
- RTK root CLI evidence is Apache-2.0, but that does **not** approve the BSL-licensed engine/proxy components or any combined distribution. No legal/compliance approval is asserted or invented.
