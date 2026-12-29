# License/provenance evidence — review group A

**Status: BLOCKED / REVIEW_REQUIRED.** This is an evidence inventory, not legal approval. The requested committed paths are not present at the audited commit, so provenance and license obligations for those source trees cannot be established from committed files.

## Repository identity

- Origin (fetch/push): `https://github.com/Sigit-AP/know-your-context.git`
- Audited ref: `HEAD`
- Audited commit: `4064f32e9e79abe3ca0e9195f4373511894faf60`
- Working tree was clean for tracked files before this report was added.

## Scoped path results

| Component | Exact requested path | `HEAD` evidence | Nested `LICENSE`/`NOTICE` evidence |
|---|---|---|---|
| Graphify | `src/graphify/` | **Absent** (`git ls-tree -r HEAD -- src/graphify` returned no entries) | None committed; no tree, files, or gitlink |
| CodeGraph | `src/codegraph/` | **Absent** (`git ls-tree -r HEAD -- src/codegraph` returned no entries) | None committed; no tree, files, or gitlink |
| Headroom | `src/headroom/` | **Absent** (`git ls-tree -r HEAD -- src/headroom` returned no entries) | None committed; no tree, files, or gitlink |

The same three paths are absent in the repository tags `v0.2.0` (`26af8c66d855d6e67eadf1816adf5393312c8a19`) and `v0.3.0` (`e0954a98c2dec985be92b14b54f352b05dba4d14`). No submodule/gitlink entries were found.

## Repository-level license evidence (not component-specific)

- `LICENSE`: Git blob `d645695673349e3947e8e5ae42332d0ac3164cd7`; SHA-256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`. Text identifiers: `Apache License`, `Version 2.0, January 2004`, standard sections 1–9, and the appendix placeholder `Copyright [yyyy] [name of copyright owner]`. No component owner is named in this file.
- `NOTICE`: Git blob `125759bc7a58185ce68a57ef178077864c6c0ff8`; SHA-256 `041cf8aba926e5ace1f273e141060d4aa26abc5ef6fd42c5deee0db5d669f2c6`. Text identifiers: `Know Your Soul`, `Copyright 2026 Know Your Soul contributors`; Graphify URL `https://github.com/Graphlet-AI/graphify`; `Copyright 2026 Safi Shamsi`; `Apache-2.0 OR MIT`; pinned `graphifyy==0.9.95`; tree-sitter MIT; pypdf BSD-3-Clause.

`NOTICE` expressly says Graphify ideas were re-implemented from scratch and no Graphify source was copied. It does **not** name CodeGraph or Headroom, nor provide their upstream owners/licenses. The repository-level Apache-2.0 text and NOTICE therefore must not be treated as proof that absent third-party component trees are Apache-2.0 licensed.

## Nested-license risks and decision gap

1. **Graphify:** external provenance is asserted in root `NOTICE`, but no committed upstream `LICENSE`/`NOTICE` under `src/graphify/` exists to verify. The stated `Apache-2.0 OR MIT` dual-license claim and the pinned package provenance require owner verification against the exact upstream artifact before redistribution.
2. **CodeGraph:** no committed source tree or license/NOTICE evidence exists at `src/codegraph/`; any adapted ideas or externally sourced material cannot be classified from this commit.
3. **Headroom:** no committed source tree or license/NOTICE evidence exists at `src/headroom/`; any adapted ideas or externally sourced material cannot be classified from this commit.
4. **Missing owner decision:** an identified repository owner/legal reviewer must decide whether these are (a) intentionally external comparison references, (b) vendored/redistributed material requiring per-component notices, or (c) absent paths that should block the intended release. Until that decision and source/artifact evidence are recorded, disposition remains **BLOCKED / REVIEW_REQUIRED**.

No legal conclusion is made by this report.
