# Markdown export: validate discarded fields without materializing their DOM

Source GO, native pending. Base TUI ce0fb189766649bf7780018b6e11c98e517b1fb9 plus existing earlier Markdown row projection; exact current cumulative actions.rs ccf9899de96ff3c9ff19bfac31daf90d321cccfd → b5a6ba6611f26ff4aa19e09bebe38a0f2119ef00. Candidate SHA256 1193330bd5306c3442d76a63b648b55b8f7c0b43bbc8bcbf675f39f1994d4e98, patch-id 715c6131b9b0b2092b7f1b675c00aa96387d28ac. Exact cumulative root apply check passed. No shared edits or publication.

## Actual route and minimum

Client::json receives raw HTTP bytes and deserializes with pinned serde_json; prior MarkdownExport reads each whole row as Value, then original markdown_row drops fields writer ignores (files/metadata/etc). Large inline attachment bytes still create full allocated DOM/string before drop. Minimum is validated parsing of those bytes, not retaining them. Reuse existing visitor with levels 3 (row's union of writer-observed top-level type/text/command/output/content irrespective of order) and 4 (validated discard). Keep observed Value fields and existing markdown_row/workflow writer unchanged. No change to JSON export path, transfer payload, API/wire, pins or dependencies.

## Validation equivalence

- Ordinary discarded values recursively use deserialize_any; JSON parser still validates UTF-8, string escapes, numbers, nesting, arrays/maps. No IgnoredAny. Discard result Null only where value cannot be observed; wrong envelope shapes still fail original check. Map keys parsed as String as before; duplicate retained fields last wins and discarded duplicate values all validated.
- First serde_json reserved RawValue/Number key still delegates to actual Value via existing FirstKey/MapAccessDeserializer, including malformed raw, extra key, number representation and current feature differences. For row a reserved representation yields original Value before markdown_row. For ignored reserved representation Value is fully validated and dropped; no claim of allocation saving on that exceptional path.
- Only private Client::json JSON deserializer is used here; its original well_formed repair and trailing bytes policy unchanged. No raw input bytes removed; malformed errors preserved exactly. Ordinary writer byte equivalence including heading/flags, malformed shape, tool output, reasoning and shell output checked. Existing full Json Value and pretty writer remain untouched.

## Measured phase (not full application)

Exact prior/current visitor compared to new with exact real Markdown writer, current SessionInfo title/time, pinned serde_json1.0.152 etc from native build, rustc1.100.1 optimized CPU8. Seven adjacent old/new/old fresh processes for each fixture; input bytes held in both to model Client raw buffer. Raw bench.txt, wall parse and parse+render medians, Linux thread CPU ticks (paired), VmHWM includes stand/source owner. Stress is synthetic, not usual prompt size.

| Fixture | Parse old→new | Parse+writer | VmHWM KiB old→new | paired CPU ratio |
|---|---:|---:|---:|---:|
| 1.3KiB ordinary |13.511→13.681µs|21.062→21.363µs|1678→1676|1.000|
| 274KiB small metadata |3.201→2.108ms|4.211→2.818ms|3502→3044|.672|
| 525KiB retained text |5.124→4.803ms|8.577→8.290ms|7750→7732|.975|
| single 32MiB ignored literal |34.364→10.784ms|34.376→10.795ms|67166→34480|.320|
| single16MiB escaped ignored literal |104.819→100.241ms|104.833→100.253ms|42620→26248|.980|
| distributed125MiB old large corpus |45.048→38.630ms|46.171→39.598ms|131452→130904|.778|

Paired parse ratios .991/.655/.946/.333/.975/.844; adjacent old/old .956/1.143/.960/1.062/1.044/.948. Ordinary CPU neutral/no material regression; escaped input still needs parser scan/unescape scratch so speed nearly same but peak ~16MiB less. Raw single field removes ~31.92MiB peak and ~68% parse CPU; distributed corpus already row-projected in prior patch so incremental peak reduction only ~548KiB. No whole app/FPS/typical user memory claim.

## Equivalence and native gate

Exact source suite compares old current parser, new and full Value, actual Markdown output strings or exact error strings. 343 generated mixed fixtures +21 raw malformed/duplicate/reserved + depth115–140 arrays/maps in ignored/row/observed keys, 1 invalid UTF8, each four flags and direct/repair, all pass (parity.txt). Native extended existing markdown_export_projection_preserves_value_validation_and_output with raw/number/duplicate/location cases, depth and 4MiB ignored file, type order; native not run by subagent. Native root serial: CARGO_BUILD_JOBS=1 cargo test -p opencode-tui --lib markdown_export_ ; CARGO_BUILD_JOBS=1 cargo test -p opencode-tui --test all actions::export_saves_markdown_or_sanitized_json_and_shows_the_path ; existing transcript copy/failed malformed cases. No product behavior change beyond dropping unneeded work.

Bench fixture generator make.py, raw-big SHA256 0f8ad0acdc5096844ad6bd2beca20794d8be1f1d07cc492e74c5ed09137b35c2, escaped-big SHA256 e00b9d687086fca2418ced382cad5e5918c6630f832c35c52cb8d536f8b81985; generated input/binary disposable and removed after evidence. Prior corpus retained in prior fixture folder.
