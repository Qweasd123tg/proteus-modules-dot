# Extensions SDK: classify file icons without reparsing the catalog

Production upstream: [Proteus-desktop-extensions 9b9334bd](https://github.com/Proteus-harness/Proteus-desktop-extensions/commit/9b9334bd89178befdd56abb57e3757fe5f511477), `sdk/src/format.rs`, Git blob `2dbeb9a099de7678d1c65feb78deef663cb45fbf` → `34ca493f27e0b86ca86748d3cd5807940cd00f29`. Compared with Dot coupling tree at `9e029a0515827797e6300065496cb8eb7e6fc5c8`. Different from #0125, which handles preview language in the Files package, not the SDK icon classifier. No edits to the Files extension, host, protocol, permissions or registries.

`file_icon` selected a Lucide icon by splitting whitespace-separated catalog strings on every call. The catalog is fixed, so match the normalized suffix directly; keep the original Unicode-lowercase behavior and borrow already-normalized ASCII suffixes. Whole-name and dotfile rules still win before suffixes. A consumer of the SDK helper now pays for neither catalog tokenization nor a suffix String for a common path like `src/main.rs`. The Files extension has a more specific classifier; the SDK path is not a claim about every file row in every view.

**Native check, Rust 1.95.0, edition 2024:** complete stock production file, `-Dwarnings`, 1/1 stock test before and 1/1 after with additional regression assertions on the same test. Companion fixture compared 1,524 icon results, including all original suffixes with generated ASCII case combinations, fallbacks, directory and dotfile overrides, Unicode basename, fullwidth suffix and Kelvin folding. Byte-identical UTF-8 TSV: `86bd39fd04b504d5f8cd8d56516f05678bbeb288bb706fd5386da4ae15850a6d`. Rustfmt clean. Strict forward/reverse Git apply restored identical sources.

**Local proxy only.** Counting allocator separately: ordinary lowercase ASCII suffix and unknown lowercase suffix (including 7,000-byte suffix) 1 → 0 allocation, uppercase/mixed ASCII and non-ASCII Kelvin 1 → 1, no suffix 0 → 0. In optimized binaries without counting allocator, 650,000 synthetic lookups over the same 13 representative paths: six A/B samples per side in alternating ABBA order on a shared runner, median **167.13 → 29.97 ms**, ranges **153.87–194.88 / 23.60–46.66 ms**. No Cargo invocation, dependencies, extension process, GUI, FPS or whole-app memory test required for the std-only projection.

Patch SHA-256 `0a98bae068b5ec7cb8003186465fdbd136ee2cbf678f86f6343aed022ff88db6`; companion SHA-256 `826b7d4a8aebb43cf1c64f9a95675eba389e1eeef0582350647cdec1472ea3db`.

To reproduce, point the compile-time variable at the full production source of each variant and run the same companion file:

```sh
export PROTEUS_FORMAT_RS="$PWD/sdk/src/format.rs"
rustc +1.95.0 --edition 2024 -Dwarnings --test "$PROTEUS_FORMAT_RS" -o stock && ./stock
rustc +1.95.0 --edition 2024 -Dwarnings -O --cfg track fixture.rs -o check
./check oracle > icons.tsv
./check count
rustc +1.95.0 --edition 2024 -Dwarnings -O fixture.rs -o bench
./bench time
```

[Production patch](../ready/0391-extensions-sdk-compile-file-icon-catalog.patch) · [fixture.rs](../diagnostics/file-icon-catalog-fixture.rs).
