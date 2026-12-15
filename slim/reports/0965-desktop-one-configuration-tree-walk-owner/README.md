# ARCH197 · One owner for configuration catalog traversal

A configuration scan now keeps its input identity, deduplication sets, entry and
metadata budgets, and collected results together in one private walk state.
Recursive calls pass only that state, the directory, and depth, instead of
forwarding seven independent input/state parameters at both call sites. No extra
pass, heap allocation, public contract, or config validation is added.
**−13 production lines / −153 source bytes** (+42/−55).

The same directory/file identities and ordering, interesting-path filtering,
metadata and directory budgets, first warning, symlink canonicalization, current
alias, and manual file fallback remain. Discovery still reads only optional
profile labels; the actual config loader and validation are unchanged.

| Route | Before tree | After tree |
|---|---|---|
| Current Desktop `584a72fd5e955e40582f36ab64ba06b1f34be484` | `414c38af7f9c92fd840ee097025109b4b7b7e8f1` | `22fa83622f53da2c1b15634aa739c9426d2c3bbc` |
| Pristine historical `8814d334d39484e34da734d324d1e34ff415cc53` | `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64` | `539c81dd743ed61abf9dc04c176628b061932a0e` |
| Archive through #0959 on Dot `f266e1d31911ed674b1a010e11a89590aa5c1999` | `0a8a0ffeaa0996ee4d9f53ab27e50ee7d6344f09` | `feae4cb86b02bb6d27a7531e8c764a1df9295f75` |

One patch SHA-256:
`d065306b03dd235d4b76673d92f9f493784226a96c721262f360618eebdf9790`.
Strict exact forward/reverse on all three, including 122 prior historical
patches reversed to pristine stock. Rustfmt checked all six files. Seven
stock source tests, config-home resolution, and profile metadata/parsing are
byte-identical across each pair. Each route uses the exact same before/after
catalog source and stock tests.

## Runtime evidence and limits

Native Rust 1.100.1 compiled the real catalog module and ran its seven
unmodified filesystem tests plus a fixture projection matrix, **8/8 on each
side**. Stock test inputs included canonical aliases, directory deduplication,
ignored locations, optional JSON/TOML metadata, oversized presentation, and
the catalog limit/manual-fallback case. The synthetic matrix checks 20
root/current combinations per side and compares ordered visible rows, titles,
current markers, entrypoint flags, duplicates, and diagnostics. The complete
trace has the same SHA-256 on both:
`6ea81b5dbe612365d9c9349f20e493f5cb711937bdb4003499938bf3876513f0`.

The three corresponding before/after source pairs are identical, so the
archive/pristine test evidence reuses the latest two binaries. The fixture
reads synthetic directories only, with real JSON/TOML parsing and filesystem
operations. No GPUI picker, external config loader, real user's directories,
whole Desktop build, memory or latency claims. Build fixture: `host.rs`,
`run.sh`; warmed Rust artifacts may be supplied through
`PROTEUS_CATALOG_RLIB_ROOT`.
