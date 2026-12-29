# Graphify: pinned path-scoped internal ingestion eligibility

Source `/root/src/graphify`; HEAD `10130e79ed9caf8f60d998073e097531eaa1a395`; tree `2401e67ddcaa983156e54dd672926e29a126e0bc`. Clean working tree. 1068 tracked files were byte-compared to pinned Git blobs; every record in `graphify-eligibility.json` has a Git blob and SHA-256. No KYC/src audit was repeated.

## Decision

**748 eligible; 320 excluded.** Existing user authorization is evidenced by `FINISH-COORDINATOR.md:4,15-17`, whose hash is pinned in JSON. This is an engineering selection, not legal advice, legal approval, or an invented signature.

Root `LICENSE` is Apache-2.0 (grant `LICENSE:67-72`); `NOTICE:4` applies it to the product; `pyproject.toml:10-11` corroborates. `NOTICE:6-8` retains MIT for prior unspecified portions; `LICENSE-MIT` is retained, not treated as a blanket MIT election. Recursive license-name inventory found only root `LICENSE`, `LICENSE-MIT`, `NOTICE`; no nested license/notice files.

## Exact rules

Apply JSON rules in order using case-sensitive `re.search` against POSIX relative paths; then include tracked regular UTF-8/NUL-free text under the root declaration. Per-file records and allowed/excluded arrays are authoritative for this HEAD. Unknown or changed paths default excluded.

| Rule | Count | Reason |
|---|---:|---|
| X_WORKED | 36 | Example/mixed/third-party/synthetic corpus and generated outputs; provenance is not inherited from names or URLs. |
| X_SKILLGEN | 268 | Committed generated skill artifacts/snapshots; exclude for corpus methodology. |
| X_GENERATED | 6 | Generated graph/cache output or dependency lock resolution. |
| X_VENDOR | 1 | Vendor/dependency/build scopes; resolution.py conservatively excluded because its vendored stdlib-name set has no nested attribution/license. |
| X_ASSET | 9 | Binary/visual assets and trademark/provenance scope not independently established. |
| X_NONREGULAR | 0 | Symlink/submodule/non-UTF8/NUL-containing files are not eligible. |

`worked/**` is excluded, including synthetic/mixed/generated examples (`worked/httpx/README.md:1-3`). Generated skill files and snapshots are excluded per `tools/skillgen/gen.py:1-7,647-660` and `platforms.toml`; editable fragments remain eligible. `graphify/extractors/resolution.py` is excluded whole because `:2521-2529` identifies a vendored stdlib-name set without nested attribution/license. Binary/visual assets, fixture caches and `uv.lock` are excluded. CDN URL strings in authored templates are not bundled bytes; nothing was fetched.

Text markers were scanned; restrictive-looking test strings are fixture literals, not operative license headers. No actual restrictive per-file declaration was found in this bounded scan; this is not a universal provenance warranty. Preserve license/attribution sidecars. Corpus materialization/admission remains downstream and must reverify hashes. No source execution, benchmark, provider edit, commit or upstream mutation performed.

## Verification

Inventory assertions: 1068 unique tracked paths, all bytes equal pinned Git blobs, upstream clean unchanged. Initial exploratory shell listing was pipe-truncated (exit 141); this report relies on the complete Python inventory.
