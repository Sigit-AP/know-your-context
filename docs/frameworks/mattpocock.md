# Matt Pocock — the craft of the change

Karpathy decides *how small*; this decides *how it fits*. The question is always
"would this look like the code that was already here?"

## Smallest correct diff

The diff should be the size of the idea. If a fix needs four lines and the diff
has ninety, something other than the fix got included. Match the surrounding
style even when you would write it differently — consistency beats preference in
code that will be read far more often than written.

## Tests pin behaviour, not structure

A test that asserts `idx_symbols_lower_name` exists pins an implementation
detail. A test that asserts a case-insensitive lookup returns the same rows pins
a behaviour. When a schema change invalidates an object-surface assertion, the
obligation is:

1. re-express the assertion on the new surface, **and**
2. keep the behavioural intent, **and**
3. keep the test — never delete or skip it to make the suite green.

Renaming `test_tail_query_uses_name_tail_index` to
`test_tail_query_is_one_symbols_scan` is correct when `name_tail` is gone, as
long as the test still proves the query is bounded and still returns the right
rows.

## Names describe behaviour

`_insert_edges_batch` says what it does. `_helper2` says the author was in a
hurry. A name is the cheapest documentation in the file and the only
documentation that cannot go stale.

## Deep modules, narrow interfaces

A wide shallow module forces every caller to know its internals. Prefer one
function that does the whole job over five that each need orchestrating at the
call site. The test of a good boundary: the caller changes rarely, the internals
change often.

## Refuse to silence

`# type: ignore` on a real type error is a lie with a comment. Fix the shape. If
the shape cannot be fixed without redesign, say so — that is a finding, not an
inconvenience.

## Scope creep is a diff defect

A working change plus an unrequested cleanup is two changes. When a linter
reports pre-existing violations in files you did not need to touch, the correct
output is a note, not 22 silent fixes bundled into an unrelated diff. If a
cleanup is genuinely required for the change to land, it is declared in the
scope up front.