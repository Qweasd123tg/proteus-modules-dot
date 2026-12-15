# ARCH189 Core #0916 — one owner for CLI command classification

**READY, scoped source/native parser evidence.** Applies to Core
`438d692256c7ba7816752ce707d71127a6ceed73` and the exact archived Core
series through #0910 at Dot `53fd38a9a7767714f48fa57036d49dde21b3f0e3`.
Patch `candidate.patch`, SHA-256
`f12b8f163f04167328d3f9f02e154b4a8b2b9a849f21eed72951db9bdc937bcd`.

## What disappeared

The CLI classifier already matched the exact token `init`; the private
`parse_init_command` method then reclassified the same namespace and wrapped
the profile in an `Option`. For input that has entered that arm, its old
`None` branch was unreachable: an empty tail is Coding, one token is either
a known profile or the old unknown-profile error, and a longer tail is the
old usage error. All other classifier arms returned a command or an error.
Now the classifier owns the `init` tail in its existing arm, returns the
selected `CliCommand` directly, and the duplicate classifier and outer
unreachable `invalid command` case are gone.

Production source **+39/−50, net −11 lines**; shipped test +19/−15 plus one
test-only import substitution, overall **+59/−66, net −7**. The old private
init tests now exercise the real command route and keep the default, all
four explicit profiles, nearby Doctor ownership, and refusals for unknown/excess arguments.
No new abstraction, dependency, or public surface.

The `InitProfile` enum, profile generation and install implementation,
raw Clap token handling, command set, parsed payloads, reserved-namespace
matching, ordinary task fallback, prompt replay parsing, exact HTTP/TUI flags,
HTTP validation and fresh-stdio parent check remain intact. In particular
`run_cli` still classifies before parent validation, and performs both before
runtime/config/profile effects. A reserved bad command still fails in its
own arm: no malformed command can reach ordinary inference as a result of
the change. No permission/wire/storage/durable lifetime changes. `init`
does not gain new syntax; typically entered shell tokens `init safe` and a
single quoted token `"init safe"` retain their different meanings.

## Git evidence

18 exact current/archive tree checks; strict whitespace; candidate before
or after the rest of each stack gives the same tree. Reversing this candidate
alone yields the exact previous tree, reversing the full schedule yields the
original tree; both checked in a separate temporary object directory.
Current combines with the 20 unapplied-in-current Core patches (#0799–#0910,
Core lane only). Historical stack contains 84 patches, excludes #0631/preserves
the existing archive variant for old #0693, and also tests the distinct
64+HBO fixture without counting optional fixes. Manifest pins each borrowed
patch against the exact Dot object.

| Input | Before | After |
|---|---|---|
| historical stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `6b8df35f70e1b8ddf1dc3e64322094e6397e855b` |
| latest stock | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `219d376cb314129cd8ec6968e42022810668d460` |
| historical +84 | `1aa6323ee38b525caea5635d5810940dee292ff5` | `eed1738c812d3fe25a46c12b627b1a109ab4ed94` |
| latest +20 | `afb61862134c334441fc7f5bf5a0c265724adbc2` | `e809c00f429c4cac11873a76f9cb3f53171d4464` |

`equal-untouched-program.tsv` proves paired equality of the full main source
outside the test-only import, including the gate and `run_cli`; the install
and embedded profile machinery outside the removed parser; untouched HTTP,
TUI, and inspect helpers. `fixture-receipts.tsv` pins the source each native
fixture actually compiled.

## Native differential

Rust 1.100.1; exact prod classifier+option parsers, real Clap and SDK `SessionId`
types, extracted exact main Clap grammar, permission-mode resolver and pre-launch
scope gate, exact HTTP configuration validator and TUI startup parser/ID grammar.
No hand-written emulation of those owners. **16/16 tests each on 8 tree variants
×2 repetitions** (13 shipped CLI tests +3 witness tests). **7,850 normalized
outcomes per run, 62,800 paired byte-equal A/B comparisons**. Each complete
trace is 1,305,203 bytes with SHA-256
`9983f19a872ff2636de53e4b2ca653eb4cc2cabf87009abdfa5a0d0884bd0c33`.
Random default HTTP tokens are shape-checked, not logged; explicit known fixture
tokens, bind/origin/ready semantics and errors are compared. The matrix covers
known/unknown values, malformed arity, reserved and ordinary argument sequences,
raw and Clap entry points, HTTP/TUI parsing, and parent-gate error order.
Mutation controls deliberately select the wrong default profile and change the
unknown-profile diagnostic; both caught by the exact witness. The targeted 36
rows are retained; full trace is reproducible by the runner.

`python3 -B arch189-core/verify.py`; from this directory
`./run.sh stock-before stock-after current-before current-after archive-before archive-after current-pending-before current-pending-after negative-profile negative-diagnostic`.
No full Cargo/Core build, no actual profile installation, listeners, child spawn,
model requests or app sessions. This is parser behavior, no RAM or speed claim.
No repository refs/remotes written.
