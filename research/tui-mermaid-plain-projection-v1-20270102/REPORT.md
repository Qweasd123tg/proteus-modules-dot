# TUI Mermaid plain text projection V1 — SOURCE GO, native/performance HOLD
Live Proteus-harness/Proteus-tui branch proteus base 27ce6da4fce8441bf6b4a56fea8926b9773da2f7 confirmed at 12:20. Applicable packages/cli-rs/AGENTS.md e70a46b3e8907b472a6594868efb447192146d12 only under recursive tree. Pure diagram text/layout; no tool/agent/security/IPC paths, no public API/dependency/pin changes. Prior notes/PR searches split_lines/parse_lines/TextRun/timeline.rs none (not proof of full search visibility). Independent of prior Find, GitGraph, Gantt, sequence/empty group; no sequence source changed. 
Exact identity: {
  "base": "27ce6da4fce8441bf6b4a56fea8926b9773da2f7",
  "path": "packages/cli-rs/crates/mermaid/src/core/text.rs",
  "original": {
    "blob": "637891f4838cf29da42878106d72819bad1e53b6",
    "digest": "cc3dde7204223aede9b1161d04935815606db41590eda926e24f431c029df417",
    "bytes": 12796
  },
  "patched": {
    "blob": "065ac94598eb7e28da002dc74d2e4fe597f307c6",
    "digest": "2b9bb560e54c2615ba82acc4a751db467d3a22eb7ad336b330c56514a950d751",
    "bytes": 14391
  },
  "patch": {
    "digest": "3fc50cd8f610d3cfb7fd2bd22420b69e7cc8b42458c20f1088baae3db81fd8d7",
    "bytes": 2623
  },
  "hunks": [
    "@@ -137,9 +137,27 @@",
    "@@ -294,7 +312,31 @@"
  ]
}
Patch /agent_notes/proteus-tui-mermaid-plain-projection-v1-20270102.patch. Fetched original UTF-8 bytes at exact commit, reproduced Git SHA1 blob; strict two unified hunks at stated exact context/counts/offsets, no search/fuzz, forward exact candidate and reverse original byte-for-byte. Source-only no git subprocess, native build or execution/publication.

## Exact equivalence
core/text.rs lines110–142: original split_lines calls parse_lines, which BREAK.split then js_trim each line, scans EMPHASIS.captures_iter; for every nonempty unmatched gap it constructs owned TextRun.text with current style; consumes nonempty tag match and updates italic/bold flags; pushes nonempty final suffix. Final TextLine.text concatenates exactly those unmatched gaps in order, returns only plain String from split_lines and drops styled runs completely. Candidate uses same BREAK, same js_trim, same EMPHASIS regex whole matches via find_iter, same offset initial/updates, same strict positive gap condition and suffix, pushes original &str fragments directly to final String. No new normalization, whitespace trim, tag matching or HTML/entity decode rules. Empty input yields same line(s) as regex split; leading/trailing/consecutive break tags unchanged, tags-only line yields empty String (not dropped). Malformed markers still preserved if regex doesn't match, matched nested/mismatched open/close removed equally regardless of flags; all Unicode bytes, U+85 (js_trim deliberately excludes), BOM/whitespace, combining/emoji, CR/LF and tag case/whitespace unchanged. Rich parse_lines and its style flags untouched for all actual rich drawing. No dangerous markup or execution paths; pure visual projection.

Pinned regex evidence: packages/cli-rs/Cargo.lock blob46fdecb3d006924ea0fcb45959d1f5a05b46bff5 locks regex1.13.1 checksum f020237b6c8eed93db2e2cb53c00c60a8e1bc73da7d073199a1180401450218d. Official rust-lang/regex tag1.13.1 resolves commit2b527599eb9eea0dcc288c704584f242f26a5c61; src/regex/string.rs blob627a6c1378b2929dce1ec9eb2da2e4d05857f088 lines283–287 find_iter and 408–418 captures_iter documented same successive nonoverlap matches except capture group info, full match only needed. Actual EMPHASIS includes literal angle delimiters and cannot produce empty regex match (empty *text* allowed). Registry tarball not downloaded; native must resolve exact lock.
Pinned Rust1.99.1 alloc/string.rs blob256efc6c44f7d8db1f5cc3acc89839f2b71f4a6c lines2423–2428 FromIterator<&str> creates String::new, generic Extend2543+ and SpecExtendStr 2559+ for map iterator pushes each slice; original runs.iter().map(..) is generic iterator. New final String exactly same nonempty fragment append sequence, capacity behavior of final String preserved. No claim about allocator implementation, outer Vec in-place reuse, actual memory or runtime. Added test compares exact Vec<String> and each final String.capacity on 11 ordinary, tags-only, breaks, Unicode, malformed and nested samples against unchanged parse_lines oracle. Existing rich styled TextRun test remains unchanged.

## Actual callers/producer
Read all 32 mermaid/src .rs paths pinned. Direct plain split_lines call sites: core/text.rs78,88 measure labels/text box; flowchart/labels.rs116,123 edge label layout; flowchart/layout.rs349,370,375,942,967,1238 subgraph/edge layout; flowchart/routing.rs69,175 routing geometry; state/parser.rs114 note plain text decode, state/layout.rs266 note size, state/routing.rs26 label; timeline.rs149,155,156,193. Flowchart/drawing.rs127,144,158 explicitly calls rich parse_lines, still exact. No direct sequence split_lines or parse_lines call in sequence drawing/placement. Preserve line counts and output bytes across all. Count-only callers .len() could use a separate pure BREAK count helper later; not bundled.
Actual normal render.rs5ee90771f32d5e756664c31366d3b6d5ac0f3781 matches Kind::Timeline -> timeline::parse, draw, timeline_lines. timeline.rs f994beaffaca4f0578f343a031e24ce5ccbb2525 lines53–95 accepts repeated periods and event, no identity uniqueness constraint; 136–225 layouts split plain period/events. Fixture source "timeline\n" followed by2048 copies of "<16 ASCII P chars>: <32 ASCII E chars>\n", one event each, no title/section. Actual 4096 split_lines calls with one nonempty plain fragment each. Stock at least4096 logical temporary TextRun strings and runs Vec owners eliminated, 2048×(16+32)=98304 logically duplicated run-text bytes (final output text still allocated, not removed). Grid body width16+4+3+32+1=56, height4096, area229376 <250000 Canvas limit. This is arithmetic source workload, not observed allocation counts/CPU/PSS. Ordinary short graph gain expected smaller; tagged many small fragments removes per-run intermediate allocations/regex capture state but exact final String growth unchanged. Large native frequency unknown; no global claim.

## Native and ordinary controls
Native package opencode-mermaid Cargo.toml730cc8a070e03a4b064898c4a10ba88c6497785a integration all binary tests/all/main.rs ed69b095b904f9cf972f638de86c96632c1c100a, TS oracle tests/all/oracle.rs ec9baa1d187542d0a462885a5885de1f9bfafac4. Keep all, full corpus (timeline,state,flowchart including rich styled outputs), existing unit parse_lines style tests. Test-only fixtures identical between stock and candidate for plain/decoration 1/8/128/2048 labels; whole timeline producer above, state note and flowchart rich/plain path with nested, unmatched/unknown tags, empty tags, uppercase/multiple BREAKs, Unicode trim/U+85/emoji/graphemes, whitespace before/after tags, control/CRLF/empty input. Actual grid dimensions and all cells glyph/style/attrs, complete Rendered enum/Run sequence and exact foreground/background, line counts, error/syntax prefix and too-large Code unchanged. Unit function output bytes/capacity old projected parse_lines vs direct. Separate phase A/A positive stock logical run count and independent release A/B counting allocator and live requested peak/late release; actual native draw and full render separately CPU/wall. Distinct ordinary no markup, one/multi-line, rich decorated and malformed, Unicode controls; A/A noise then repeated no cherry-pick. Native and measured acceptance HOLD until actual evidence, no FPS/PSS claim. No execution.


Independent SOURCE GO: exact pinned regex1.13.1 documentation confirms captures_iter overlaps identical find_iter whole matches. Exact nonempty gaps, suffix, BREAK and js_trim preserved including malformed tags, BOM/U+85, Unicode. Pinned Rust1.99.1 String append sequence identical. Outer Vec capacity/in-place reuse may differ; no actual RAM or allocator measurement. Native rich/grid/syntax and ordinary controls HOLD.