# ARCH203 · Desktop #1001 · One interpretation of the old-file header

The read-only diff parser used to interpret a unified `---` old-file
header separately depending on whether it started a block. It now records
the new block, accounts for the raw line, and lets the common header arm
interpret the path. Git and apply_patch start lines still initialize
their own metadata and are not rendered as source rows.

Detecting a boundary remains separate from interpreting a path. Inside
incomplete hunks, source text beginning with `---` or `+++` is still
source text. Clipboard bytes, recognized markers, quoted paths, status,
line numbers, and public types are unchanged. This is a code simplification,
not a claim about render time or memory.

**+7/−15 product lines** (net **−8**, **−173 source bytes**), one file.

## Exact patch checks

Desktop current: f00a3739aebe3b2aed6db43e5212dc491823747b.
Historical base: 8814d334d39484e34da734d324d1e34ff415cc53.
Dot: f3d7a47473f4c975677d55599eb4b0f77fe2a586.

| Route | Before tree | After tree |
|---|---|---|
| Current | 6e0ab12e796228dfbeffaa7728c5f3c81f2379b0 | 4dbc2e99813db1e4aa1c3c7d50e9ebda542e6f79 |
| Pristine historical | b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 | 59f96ea3ee8955312add76607aa7f26e8a41eafe |
| Historical + 133 Desktop patches | c862cf707a67b8389c24c13eeb7abe98a99d4343 | 9ff415cd48abd37f5fa4d11f0e1466e59a69c5e5 |

All three routes passed strict forward, duplicate rejection, whitespace
and exact reverse checks. Reversing the 133 historical predecessors
restored the pristine tree. Patch SHA-256:
d01646ef256150d2a0347a4f01396bd2adfd59bedcba4a4bcbc83b0b32e55dc3.

## Native headless A/B

Rust 1.100.1: **18/18 on each side** (16 stock tests and two new fixture
checks). Current and composed historical sources are byte-identical both
before and after; the crate manifest and direct Serde lock entries also
match. The same native A/B thus exercised both exact source pairs.

The fixture matrix checks **8,640** synthetic inputs and compares all
fields of **13,824** output file cards per variant, including exact
clipboard bytes. It mixes plain and Git headers, apply_patch markers,
binary notes, CRLF, Unicode and quoted paths, truncated or malformed
hunks, and header-like changed lines. A separate expected-output fixture
checks a plain addition, Git deletion and apply_patch rename together.

Uncompressed traces were byte-identical, SHA-256:
9f24fc9a5db166e33db01fb8d548809f16597c71a58071dca09656b55edadd8d.
No external commands from the diff inputs were executed; no native GUI,
worktree edits, startup measurements or whole-app memory checks.
