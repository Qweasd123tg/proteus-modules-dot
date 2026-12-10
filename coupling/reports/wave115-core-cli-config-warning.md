# W115 — keep CLI config directory diagnostics lean

Exact Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`, source tree
`0de6d898279f6699b67db599c2fe49f5099446b2`. Duplicate check against Dot
`1e24ea9e102c18a4faa1b3d630baf9741f7bdc91`: an older config-core diagnostic
already orders its own filters but does not touch this `init`/`doctor`
warning. Dot #0144 changes preset wording separately.

The sibling-config warning now filters the file name and extension
before asking whether it is a file. Only candidate entries still call
`Path::is_file` (which follows a symlink, as before). It formats the
paths directly into the message instead of allocating each displayed
path, collecting the strings, joining them, then copying the join into
the result. Directory loading, include and permission logic, path
classification, warnings order, and generated config files are not
changed.

The exact native oracle checks sorted output, Unicode, a synthetic
non-UTF-8 Unix filename, symlink-to-file inclusion, broken symlink
exclusion, non-config files and a config-looking directory. It compares
full bytes to the prior formatting sequence.

## Exact synthetic A/B

`extract.py` extracts both production functions. At each unchanged
predicate invocation the witness increments a counter and then calls
the real `Path::is_file`; no metadata access is mocked. This counts
calls from the function, **not kernel syscalls**. An attempted
`strace` was denied by the environment and was not escalated.
`prepare.py` creates the inert directory fixtures; `measure.rs` measures
an isolated warning, including Rust directory listing allocations and
formatting. Complete output bytes matched.

| Sibling config files / unrelated entries | Metadata checks | Alloc/realloc | Requested bytes | Extra live peak bytes |
|---:|---:|---:|---:|---:|
| 12 / 80 | 93 → 12 | 301 → 290 | 29,557 → 26,555 | 7,556 → 4,160 |
| 1,000 / 2,000 | 3,001 → 1,000 | 10,020 → 9,027 | 1,343,765 → 1,049,603 | 618,620 → 298,720 |

The old counts include the main config among stat calls. No startup,
request latency, desktop RAM, or global PSS measurement is implied.

## Verification and patch

Rust 1.95.0 `cargo +1.95.0 test --frozen -j2 -p proteus-core --bin proteus
--no-run --message-format=json`. Both compiler artifacts were rebuilt
from the exact isolated manifest (`fresh=false`). **9/9** CLI init checks
on each standalone and stacked tree (no provider, worker or external
connection started). ELFs SHA-256:
`c977ea3ee16505789324452732e456c6d4de0e80d7da8bcc8a8c6a3ecfbd1b97`
and `2786cb90e122340c185614aa4b9d3371624c41b1b057da9500b0d9527f5cbfc3`.
Logs `FINAL.tests.log`, `STACK.tests.log`, `measure.log`.

Patch SHA-256
`6b3f378ca9a582c63b57add4f6fdf1de69c289415d653d07e61fee8087437f2b`,
tree `0c52adeefce827eae287f67d16e90a345c1d4797`. Apply and exact reverse
verified in a temporary index; the same patch stacks either order with
#0144 (combined tree `73ec9e73faf5d1830b8d478927e57a018a3a5048`).

[A/B сценарий](../diagnostics/wave115-cli-config-warning/measure.rs).
