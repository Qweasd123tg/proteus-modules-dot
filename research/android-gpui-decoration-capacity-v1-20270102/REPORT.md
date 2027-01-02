# Bound GPUI decoration capacity to pending text runs on Android

SOURCE GO / native/performance HOLD. Android base 5abc0eed3b85dd504965d51273768bc313cac695; path gpui-lab/compat.py; root and applicable AGENTS absent verified. Before {"bytes":28956,"sha256":"e96981c57501b8469415a4e0d4bb60182511a5a82ec54a531a3ac4bf3bddc57f","blob":"9daedaae996f28ba96fbc1100c7385ab5e8c370b"} after {"bytes":29476,"sha256":"4e39b62d263b7ff372f1af36d881cdf58e0ff969cdf38d6a5be63acff49f9c5e","blob":"d127cb91a4f0610cea98cd1ed0dc8fbb58ee714d"}, patch 1706B SHA 9e70b2f7c7d722c3a9c8b90c000889880202ca5be1636d46ca57658e6766e207, two strict hunks independently verified.

## Scope
Android existing ABI-local compatibility transform only. No dependency pin, shared Forge, app branch, Desktop, security or IPC changes. In compat.py patch() line137 all transforms complete before refresh_source; replace_once line143 raises ValueError on zero or multiple occurrences. New source file is registered in existing map and included by identity sorted files, so previous overlay cannot silently reuse stale text_system.rs. Original source untouched; only staged overlay transformed. On needle mismatch, old gpui-pre overlay remains because transform fails before refresh_source. No extra empty-line branch. New transform runs for both Android targets, same as existing gpui-pre entry.
{
  "pinned_package": "gpui-pre =0.3.12, Cargo.lock checksum 29db89613527079737f53752eab27fb65c9a7dd94979256c65a0e590c9fd34d8. Metadata https://docs.rs/crate/gpui-pre/0.3.12 identifies zed@d2a4fb6 = d2a4fb6ded7c470be25d1541281da3882495b65b.",
  "upstream": "https://github.com/zed-industries/zed/tree/d2a4fb6ded7c470be25d1541281da3882495b65b/crates/gpui/src",
  "inspected_snapshot_files": {
    "elements/text.rs": [
      47105,
      "a65ff874faaeaa9323d953f70d1236d98c808d69ddb111dce00bcd0df892ca5b",
      "ed643841f7476172484c6294a1101966b82d5c0e"
    ],
    "text_system.rs": [
      48052,
      "25f479208bf39e0840f9f7f67d33f6370b991459c8b900f2c4faeece08ebffb0",
      "1eea420b3de47ca081c1f89bc691ad1cd092bd04"
    ],
    "text_system/line.rs": [
      73978,
      "38fffbc084c92dac1834a207acdfca73b37ccde81b81f366303f6f10aece1029",
      "56917821511ce3848ea7c0af8b8dffdb0eef68d7"
    ],
    "text_system/line_layout.rs": [
      34546,
      "76589c9dff94185fd52ead6966c1d2cb659a5a0ab943b6f79b5c2326a02b6d8e",
      "bfccb8b704df5b726c7fd65714266c13cff21f41"
    ]
  },
  "package_gap": "RESOLVED for exact source text from docs.rs crate 0.3.12, not archive bytes: https://docs.rs/crate/gpui-pre/0.3.12/source/src/text_system.rs and https://docs.rs/gpui-pre/0.3.12/src/gpui/text_system.rs.html lines 716–842 show the same pinned shape_text and capacity needle as the upstream snapshot. Package https://docs.rs/crate/gpui-pre/0.3.12/source/src/text_system/line.rs, /source/src/elements/text.rs and /source/src/text_system/line_layout.rs confirm actual owner and cache. Archive checksum is lockfile identity, not an independently rehashed archive. No archive download. Current gpui-lab/compat.py blob 9daedaae996f28ba96fbc1100c7385ab5e8c370b patches gpui-pre style/styled/taffy/window/gestures/elements div/text/list; does not patch text_system.rs or text_system/line.rs. Existing text_reflow changes measurement reuse and prepaint but still uses shape_text. No pin/shared Forge changes.",
  "pinned_std": "gpui-lab/rust-toolchain.toml blob 9c4234038e1a31878e10f59bf4eecaf3b0e1fbc7 pins Rust 1.100.1. Official pinned source https://raw.githubusercontent.com/rust-lang/rust/1.100.1/library/core/src/iter/adapters/peekable.rs lines 76–89: upper = remaining iterator upper plus cached Some(Some) item, with checked addition; cached Some(None) returns zero. peek_mut line 256 stores underlying next. https://raw.githubusercontent.com/rust-lang/rust/1.100.1/library/core/src/iter/adapters/filter.rs lines 118–121 forwards inner upper; cloned.rs lines 44–46 forwards size_hint; https://raw.githubusercontent.com/rust-lang/rust/1.100.1/library/core/src/slice/iter/macros.rs lines 213–216 exact remaining length. This composition is O(1), no traversal."
}
Snapshot exact transform forward/reverse {"old":{"bytes":48052,"sha256":"25f479208bf39e0840f9f7f67d33f6370b991459c8b900f2c4faeece08ebffb0","blob":"1eea420b3de47ca081c1f89bc691ad1cd092bd04"},"new":{"bytes":48121,"sha256":"ea8f1f5172e6e1d95d29f70d30785816261a686d5969e3299b40c543dd900fc3","blob":"328706e0d065ef8cf9228f86df4e90d9b939930f"}}; published source verified via docs.rs, archive rehash mandatory native gate.

## Actual path and proof
- Android ui/transcript.rs render_row→answer→rich_answer→paragraph→selectable constructs StyledText for each paragraph. Long-row local fixture 1000 `Plain literal display.` paragraphs, 23,998 bytes, one visible parent message row, produces 1000 distinct text elements (source-domain only, native fragmentation unknown). `StyledText::with_highlights(empty)` records delayed highlights; upstream elements/text.rs compute_runs produces one default TextRun for a nonempty unstyled paragraph, request_layout forwards runs to TextLayout::layout. TextLayout::layout calls WindowTextSystem::shape_text for wrapping/truncation and stores resulting SmallVec<[WrappedLine;1]> in TextLayoutInner.lines (Rc-owned during element/event life).
- Upstream text_system.rs lines716–838 `shape_text` initializes Filter+Cloned+Peekable iterator over original TextRuns and for every logical LF-delimited line allocates a Vec<DecorationRun>::with_capacity(32) at734. Each distinct decoration is appended at753–759, then moved directly to WrappedLine at793–797. No shrink or transform; text_system/line.rs:443–449 defines WrappedLine.decoration_runs as ordinary Vec<DecorationRun> (not SmallVec). TextLayoutInner.lines retains that Vec; render paint accesses decoration slices in line.rs:480/511. Separate ShapedLine.decoration_runs SmallVec<[DecorationRun;32]> is a different path, not part of this lead.
- Frame line-layout cache text_system/line_layout.rs:478–666 stores Arc<WrappedLineLayout> and Arc<LineLayout> geometry keyed by text+font/runs+width, not WrappedLine decoration Vec. `shape_text` constructs a new decoration Vec before querying wrapped layout cache, even on warm geometry hit; repeated real message render can rebuild and temporarily retain one 32-slot decoration allocation per logical line.
One capacity-only change proposed, not authored: replace Vec<DecorationRun>::with_capacity(32) with Vec<DecorationRun>::with_capacity(runs.size_hint().1.unwrap_or(32).min(32)). Pinned source and exact std proof confirm upper includes cached pending partial run. For valid runs sum matching text, every while iteration has positive run_len_within_line and either ends the logical line or consumes current run entirely. Each run contributes at most one decoration per line (adjacent matching decorations merge). Newline skip decrements a pending run or advances it, never adds a run. If upper <32, append count <= upper and no extra growth; >=32/None unchanged. Empty line special-case intentionally omitted. No source mutation or public layout change.
Independent peer confirmed exact existing local overlay generation, same selector/version and replace_once failure before old overlay retirement, no pin or Forge change. Actual GPUI one-run per logical line and Vec retained in WrappedLine, exact pinned Rust1.100.1 Peekable includes cached residual run; each run contributes at most one decoration per physical line.

## Arithmetic
Requested slots only, arithmetic: 32→1 per ordinary one-run nonempty logical line, 32,000→1,000 for 1000 such lines. No actual retained bytes, capacity, CPU, FPS, PSS or whole-app claimed. Run width, wraps and styles unchanged by capacity. Rich/control upper >=32 unchanged; no extra allocation for upper<32 in valid runs. O(1) additional size_hint may cost ordinary CPU; test native.
[
  {
    "text": "α\n\nB\nC",
    "utf8_bytes": 7,
    "input_runs": [
      "A:4",
      "B:3"
    ],
    "logical_line_bytes": [
      2,
      0,
      1,
      1
    ],
    "remaining_upper_at_line_start": [
      2,
      2,
      1,
      1
    ],
    "decorations": [
      [
        "A:2"
      ],
      [],
      [
        "B:1"
      ],
      [
        "B:1"
      ]
    ],
    "requested_slots_A": [
      32,
      32,
      32,
      32
    ],
    "requested_slots_B": [
      2,
      2,
      1,
      1
    ],
    "reason": "A spans two LF boundaries; cached residual lengths 2 then 1 carry across blank line. After second LF A is exhausted; B spans the later LF. Valid UTF-8 boundaries."
  },
  {
    "text": "ab\ncd",
    "utf8_bytes": 5,
    "input_runs": [
      "A:2",
      "B:3"
    ],
    "remaining_upper_at_line_start": [
      2,
      1
    ],
    "decorations": [
      [
        "A:2"
      ],
      [
        "B:2"
      ]
    ],
    "reason": "A consumed exactly before LF; newline takes first byte of B, residual B cached."
  },
  {
    "text": "ab\nçd",
    "utf8_bytes": 6,
    "input_runs": [
      "A:1",
      "B:2",
      "C:3"
    ],
    "remaining_upper_at_line_start": [
      3,
      1
    ],
    "decorations": [
      [
        "A:1",
        "B:1"
      ],
      [
        "C:3"
      ]
    ],
    "reason": "B ends on LF, C consumed complete, distinct style and valid multibyte character."
  },
  {
    "text": "1000 x separated by LF",
    "utf8_bytes": 1999,
    "input_runs": [
      "A:1999"
    ],
    "remaining_upper_at_each_line_start": 1,
    "requested_slots_A_total": 32000,
    "requested_slots_B_total": 1000,
    "reason": "Same cached run spans all logical lines. Static arithmetic, not execution."
  }
]

## Test-only fixture
Uncompiled source-only helper, actual GPUI method/fields inspected; native harness needs real WindowTextSystem/font, color values; not a substitute for full native parity or actual requested-capacity instrumentation.
```rust
// Test-only helper to insert in the pinned GPUI text_system.rs module after
// an actual WindowTextSystem and known available font are initialized by the
// native test harness. This helper is not a standalone test or an app patch.
// Compare A/A/B records; do not substitute NoopTextSystem for real shaping.
fn decoration_capacity_crossing_fixture(
    system: &WindowTextSystem,
    font: Font,
    color_a: Hsla,
    color_b: Hsla,
    font_size: Pixels,
    wrap_width: Option<Pixels>,
) -> (usize, Vec<(String, usize, Vec<(u32, Hsla)>)>) {
    assert_ne!(color_a, color_b);
    let runs = [
        TextRun { len: 4, font: font.clone(), color: color_a, ..Default::default() },
        TextRun { len: 3, font, color: color_b, ..Default::default() },
    ];
    let lines = system.shape_text(
        SharedString::new("α\n\nB\nC"),
        font_size,
        &runs,
        wrap_width,
        None,
    ).expect("native shape_text");
    let record = lines.iter().map(|line| (
        line.text.to_string(),
        line.decoration_runs.capacity(),
        line.decoration_runs.iter().map(|run| (run.len, run.color)).collect::<Vec<_>>(),
    )).collect::<Vec<_>>();
    let expected = [
        ("α", vec![(2, color_a)]),
        ("", vec![]),
        ("B", vec![(1, color_b)]),
        ("C", vec![(1, color_b)]),
    ];
    assert_eq!(record.len(), expected.len());
    for (entry, expected) in record.iter().zip(expected.iter()) {
        assert_eq!(entry.0.as_str(), expected.0);
        assert_eq!(&entry.2, &expected.1);
        assert!(entry.1 >= entry.2.len());
    }
    (std::mem::size_of::<DecorationRun>(), record)
}
```
- Verify exact locked registry archive checksum and exact compatibility replacement once uniquely. Pinned source text and actual Rust std upper contract are now proven. No pin, shared Forge or product-branch change. Native fixture required for actual Vec capacity and size of DecorationRun, plus peer review before patch.
- Need exact native same-output test for one run across multiple logical lines and wrap, empty/zero-run and zero-length filtered runs, run ends immediately before/on/after LF, CRLF, repeated LF and trailing LF, partially consumed peeked run, many runs per logical line (31/32/33/100), mixed style runs merged by same colors, multiple fonts, decorations/background/underline/strike, tabs/Unicode, line clamp and both widths. Preserve decoration sequence and all layout/glyph/wrap outputs and pixel parity, no behavior changes due malformed input. Record actual requested capacity/Vec::capacity/len and growth, exact `size_of::<DecorationRun>()`, allocations and retained/drop. Compare actual same image release A/A/B on one-run ordinary single line and many rich ordinary controls.
- Real model-free Android screenshot/bench long paragraph and multi-paragraph fixture (1/10/100/1000 logical lines), exact shape_text calls and warm cache ratio, total paint/frame CPU and requested/retained peak+late PSS after redraw, scroll and close. If no actual retained capacity reduction or stable ordinary regression, HOLD. Do not claim application-wide gain from isolated vector math.
No compile/run, no app main/pin change or counted acceptance.