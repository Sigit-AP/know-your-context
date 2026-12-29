# Competitive source provenance

Audit date: 2026-11-22 UTC. This is a provenance audit, not a benchmark run. The
three product repositories were inspected read-only; no competitor repository was
modified, and no benchmark was executed.

## Source identities

The identity is the tuple `(repository URL, local path, git HEAD, tracked-file
count)`. A product name, package name, or directory name is not evidence of
identity.

| Product / role | Repository identity verified locally | HEAD | Tracked files | Provenance status |
|---|---|---:|---:|---|
| KYC | `https://github.com/Sigit-AP/know-your-context.git`, `/root/know-your-context` | `4064f32e9e79abe3ca0e9195f4373511894faf60` | 2,041 | Available; this is the canonical KYC checkout used by the harness. |
| Graphify | `https://github.com/Graphify-Labs/graphify`, `/root/src/graphify` | `10130e79ed9caf8f60d998073e097531eaa1a395` | 1,068 | Available; remote, HEAD, and file inventory agree. |
| CodeGraph | `https://github.com/colbymchenry/codegraph`, `/root/src/codegraph` | `c30696703dcc01814d2531e24481fcbdd33572f7` | 1,695 | Available; remote, HEAD, and file inventory agree. |
| Reference repos | Named upstreams below; no checkout was found under `/root/src` during this audit | — | — | **Unavailable locally; do not treat names as materialized source.** |

The KYC checkout has unrelated untracked work from the parent task; the identity
above is from `git rev-parse HEAD` and `git ls-files`, not from the worktree
status. The competitor checkouts were clean at audit time.

## What is actually materialized

### KYC corpus and code corpus

KYC contains a frozen semantic corpus at `bench/corpus/`: 28 Markdown source
files plus `manifest.json` (29 files on disk, 59,356 bytes including the
manifest). `bench/corpus/manifest.json` records `file_count: 28`, per-file byte
counts, estimated tokens, and SHA-256 digests. The KYC code corpus is separately
manifested at `bench/codebase/manifest.json`; it records three fetched archives
(`chalk`, `requests`, and `tree-sitter-python`) and their canonical commit/file
metadata. The manifest explicitly says the local archives are canonical repacks,
not byte-stable codeload tarballs. This is the only audited, materialized source
set currently present for the three-product comparison.

The KYC competitive harness says its products are run on an identical pinned
codebase corpus (`bench/README.md`, competitive-benchmark description). Its
implementation creates per-run scratch trees for `know_your_soul`, `graphify`,
and `codegraph`; those scratch outputs are derived artifacts, not source
identity. Existing ledgers show those product outputs were given the same fixture,
`chalk`, `requests`, and `tree-sitter-python` tree names. That is evidence of a
shared input contract, not evidence that the external upstream repositories were
captured locally.

### Graphify source and references

Graphify's checkout is independently identified above. Its `BENCHMARKS.md`
identifies these reference inputs:

- LOCOMO (`locomo10.json`, n=300),
- LongMemEval-S (English subset, n=50),
- ERPNext (`https://github.com/frappe/erpnext`), and
- a FastAPI demo corpus (`https://github.com/fastapi/fastapi`) used for the
  documented inferred-edge audit.

The same document says the academic datasets are not redistributed and must be
fetched into the documented local layout. No ERPNext, FastAPI, LOCOMO, or
LongMemEval checkout was found under `/root/src` in this audit. These are
therefore **named references, not available source inputs**.

Graphify's own test fixtures are part of the Graphify repository, but they are
not interchangeable with the KYC pinned code corpus. They may be used to test
Graphify behavior only; importing them into a cross-product comparison would
change the materialized input.

### CodeGraph source and references

CodeGraph's checkout is independently identified above. Its README names seven
benchmark repositories: VS Code, Excalidraw, Django, Tokio, OkHttp, Gin, and
Alamofire. It reports a four-run median per arm and says benchmark repositories
were cloned at depth 1, but the corresponding checkouts are not present under
`/root/src` in this audit. The names and README claims are evidence of intended
reference inputs only; they are **unavailable source** until a URL, commit, and
file manifest are captured.

CodeGraph also contains extensive `__tests__/fixtures` and benchmark documents.
Those are CodeGraph-owned test material and must not be silently substituted for
the seven named reference repositories or for KYC's pinned corpus.

## Rules for one identical materialized corpus

These rules apply before any future competitive run:

1. **One manifest, three consumers.** Materialize the input once, under a
   corpus manifest containing canonical relative path, source repository URL,
   exact commit (or immutable archive digest), byte count, and SHA-256. KYC,
   Graphify, and CodeGraph each receive copies of the same bytes; adapters may
   write only outside the input tree.
2. **No name-based substitution.** A directory called `requests`, `fixture`,
   `erpnext`, or `codegraph` is not provenance. Accept a source only when its
   remote URL and exact commit/digest are recorded and verified.
3. **No mixed source sets.** Do not combine KYC's `bench/codebase` archives,
   Graphify's fixtures, CodeGraph's fixtures, and named reference repositories
   into one unlabeled corpus. Each source set gets its own corpus ID and
   manifest.
4. **Freeze before fan-out.** Hash the frozen materialized tree before copying
   it to product adapters, then verify every adapter tree against the same
   manifest. Re-hashing after each copy is required; a successful copy is not
   proof of byte identity.
5. **Exclude generated and product artifacts.** Exclude graph databases,
   indexes, caches, run ledgers, reports, `graphify-out`, `.codegraph`, and
   product-specific build outputs from source material unless a test explicitly
   defines them as an input. Never let one product consume another product's
   generated output.
6. **Declare unavailable inputs.** If a named reference cannot be fetched or
   verified, record it as unavailable and stop that comparison arm. Do not
   replace it with a similarly named local fixture, a different commit, or a
   README claim.

## Anti-duplication and same-corpus policy

- **Content identity is byte identity.** Two files are duplicates when their
  normalized corpus path and SHA-256 match; path-only matches are insufficient.
  If the same bytes occur at two paths, retain one canonical materialized file
  and record the alias in the manifest rather than counting it twice.
- **Repository identity is separate from content identity.** The same upstream
  file copied into three adapter trees is one corpus item, not three source
  items. Product-specific derived graphs remain separate artifacts and must have
  product, version, and corpus-manifest identifiers.
- **No cross-product deduplication of figures.** Identical materialized content
  is a fairness requirement; figures are not pooled. Report KYC, Graphify, and
  CodeGraph results in separate rows, with separate run IDs, tool versions,
  configuration, and output hashes. A shared input does not make a score shared.
- **No figure transfer across corpora.** Results from Graphify's LOCOMO,
  LongMemEval, ERPNext, or FastAPI inputs cannot be presented as results on the
  KYC pinned code corpus. Results from CodeGraph's seven named repositories
  likewise cannot be merged into KYC's code-corpus table.
- **Rebuild on manifest change.** Any changed source commit, archive digest,
  path set, exclusion, or normalization creates a new corpus ID. Existing
  figures remain attached to the old ID and are not silently updated.

## Missing-source risks and gates

| Missing or ambiguous source | Risk | Gate before use |
|---|---|---|
| Graphify's LOCOMO and LongMemEval files | Memory scores cannot be reproduced or compared from this checkout alone. | Fetch the declared dataset version, record license/layout, commit or archive digest, and manifest it. |
| Graphify's ERPNext and FastAPI checkouts | Code-intelligence and inferred-edge evidence cannot be independently re-run. | Record upstream URL, exact commit, file list, and hashes; otherwise mark unavailable. |
| CodeGraph's VS Code, Excalidraw, Django, Tokio, OkHttp, Gin, and Alamofire checkouts | README benchmark figures have no locally verified source snapshot. | Capture each URL, exact commit, shallow-clone metadata, and per-file manifest. |
| Any future source supplied only as a product fixture | Fixture bias can make one product's test material look like a shared corpus. | Keep fixtures in a separately labeled fixture corpus; never silently promote them. |
| KYC scratch outputs and existing ledgers | Derived artifacts can be mistaken for source provenance. | Treat scratch paths, databases, graphs, reports, and ledgers as outputs; trace inputs only through the frozen manifest. |

**Current decision:** the KYC pinned code corpus is the only source set that can
be called materialized and shared today. Graphify and CodeGraph can be tested
against it only after their adapters consume the same frozen tree. Their
repository identities are verified, but their advertised external reference
corpora are not locally available and must not be used as if they were.

## Audit evidence

Commands used against local checkouts (read-only):

```text
git -C /root/know-your-context remote -v
git -C /root/know-your-context rev-parse HEAD
git -C /root/know-your-context ls-files | wc -l
git -C /root/src/graphify remote -v
git -C /root/src/graphify rev-parse HEAD
git -C /root/src/graphify ls-files | wc -l
git -C /root/src/codegraph remote -v
git -C /root/src/codegraph rev-parse HEAD
git -C /root/src/codegraph ls-files | wc -l
```

The repository URLs, commits, counts, corpus paths, and named references above
are transcribed from those command results and from the checked-in KYC,
Graphify, and CodeGraph benchmark documentation. No claim here depends on a
repository name alone.
