# Execute plain output ownership transfer — HOLD
Base TUI ce0fb189766649bf7780018b6e11c98e517b1fb9 cumulative scratch; exact current preimage includes previous Execute CopyText candidate. No dependency on disabled Undo or other-owner changes. User-authorized TUI only; AGENTS read, no shared edits/native Cargo/product push.
- packages/cli-rs/crates/tui/src/dialogs/execute.rs 1abba98d348fa97e757454d99b86acf85ed41e6a -> 897ca42bb7da38d4d1b2975ab61209cdad27c640
- candidate.patch SHA256 b284e920a94831c137fc11e1b3d81adf0eb1c2644966447aede220d7e84710cd, stable patch-id 37eac2a2f07a7ee3fbc5e5a8562a000e9d769545. Exact root apply check passed.

## Actual reachable route and minimum
Execute block is clickable in routes/session/tools/execute.rs, opens details through independent UI action (not disabled session.undo or shell/terminal command). Detail live draw builds Cow::Owned(Shown) from immutable Snapshot, cleans raw output using existing ANSI and phase trim rules; digits/height and code pane use the same model; then content(&shown) deep clones the *entire* cleaned plain output to call Text::new before Shown drops. Given body Cow::Borrowed must continue cloning; highlighted JSON and tail slices remain unchanged.
Candidate passes Cow by value after all measurement, moves only live Owned cleaned plain text (into_plain_output) into existing Text::new, retains Given clone and old placeholder/color decisions. No new cache, persistent owner or invalidation, no changed layout, width, gutter digits, height, ANSI/trim/JSON, code pane reuse, callback, draw/selection order, clipboard source, node behavior or external API. Output copy still reads raw Snapshot and identical cleaning. Text::new(Content::from(String)) moves String into Span; pinned OpenTUI 0.9.15 Content::plain_text still creates another String and native Node::set_text copies bytes, so only outer Rust clone removed, not native zero-copy.

## Exact source proof
Actual pre-patch and candidate source Shown/Snapshot/content and previous CodePane extracted in a pinned native-linked OpenTUI TestApp fixture. 14 exact screen/capture, selected text, scroll position, resulting body and change traces for live/Given, plain ANSI+Unicode/CRLF, highlighted JSON + Logs, empty output, phase/caption/width/code changes. Unit pointer transfer for Owned confirms same String backing allocation and borrowed Given remains unchanged. Actual raw Snapshot cleaner result equals original after moving ephemeral Shown. Native root unit added execute_plain_output_moves_only_the_ephemeral_live_buffer; no native Cargo gate run by subagent. No borrowed RefCell across callbacks introduced.

## Exact actual UI preparation stage A/B — adverse repeated outcome
CPU8 rustc -O actual pinned native TestApp, synthetic output multiline plain 1/4MiB, small code. Measure full Shown construction + digits/height + content clear/new native widget preparation; no present/draw frames timed for large case. 7 independent process pairs each. Source payload generated outside timed phase; actual hidden native materialization/copies included. Not full app, no typical input/frequency claim. Median phase wall/cpu ns, final Pss_Anon KiB/peak VmHWM KiB:
| output and number of redraws | wall old -> new ms/draw | CPU old -> new ms/draw | final anon old -> new KiB | HWM old -> new KiB |
|---|---:|---:|---:|---:|
| 1MiB one | 14.168 -> 13.256 | 15.979 -> 15.926 | 15232 -> 14212 | 23032 -> 21888 |
| 4MiB one | 101.144 -> 76.530 | 101.568 -> 76.001 | 54252 -> 50156 | 62052 -> 57792 |
| 1MiB three | 13.163 -> 15.788 | 13.380 -> 15.948 | 16060 -> 16580 | 23628 -> 24212 |
| 4MiB three | 69.199 -> 78.086 | 69.317 -> 78.532 | 57592 -> 58620 | 65264 -> 66408 |
Cold source shows ~4MiB less memory and ~24% less CPU for 4MiB, actual repeated draw has higher final anonymous/HWM and median CPU on same source. Allocator reuse/host variance plausible, but no demonstrated repeat neutral. Do not claim universal memory/speedup. Cleaner already allocates capacity raw len, moving exact-capacity plain output removes a logical full clone; observed allocator-specific adverse repeat makes strict acceptance inappropriate.

Ordinary 128B actual native source prep 128 repeated old/old/new/old ×7: wall paired B/A live plain .969 (AA .975), Given plain .909 (AA .932), live highlighted .953 (AA .966), Given highlighted 1.041 (AA .928), live empty 1.050 (AA 1.090), Given empty .934 (AA1.019). CPU schedstat coarse/zero on these tiny draws, no robust ordinary CPU claims. Absolute medians e.g. plain live 16.425→16.156us; Given highlighted 54.941→57.197us. Ordinary host noise and small apparent Given-highlighted difference are not resolved.

## Outcome
HOLD, no count/publish. No state cache or further design; the source stage removes a clear duplicate, but repeat test fails user strict cost bar. Preserve evidence for independent paired rerun if requested. Native gate only if later accepted: cargo test -p opencode-tui --lib execute_plain_output_moves_only_the_ephemeral_live_buffer; existing execute pane and detail tests include highlighted; source fixture includes Given and plain; copy output integration already queued from previous candidate. Actual full app unmeasured.
Artifacts edit.py build.py main.rs fixture.rs parity.txt bench.txt controls.txt candidate.patch. Own disposable binary removed; no shared target touched.
