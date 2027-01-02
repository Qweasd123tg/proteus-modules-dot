# TUI Gantt visible-track V1 — SOURCE GO / native and measurements HOLD

Base 27ce6da4fce8441bf6b4a56fea8926b9773da2f7, branch proteus, repo Proteus-harness/Proteus-tui. Applicable AGENTS packages/cli-rs/AGENTS.md blob e70a46b3e8907b472a6594868efb447192146d12: keep UI state in its thread, do not alter generated API, Cargo from packages/cli-rs, no user session/profile. No tool, agent, permission, transport or IPC changes. One independent product file; no dependencies on prior DOT patches.

## Exact candidate identity
{
  "base": "27ce6da4fce8441bf6b4a56fea8926b9773da2f7",
  "path": "packages/cli-rs/crates/mermaid/src/gantt.rs",
  "original": {
    "blob": "0fa982023060e3cbbd503b43a37cec89f55867fa",
    "digest": "801279a927525d909d5296ac6fac76f8ed7c2cc538bd4dc87eba97e0da06415f",
    "bytes": 13972
  },
  "patched": {
    "blob": "e4102523b6e642586b62ff1e22e5dd5bfd26cea5",
    "digest": "bea721b8932a34b695537350d2f2b0edd80481841aa403b34409beae325c92f5",
    "bytes": 14332
  },
  "patch": {
    "digest": "060a1d3ef6d653af7450faa4e89a0a745b2e96dfc307a45aa021723f61ee297a",
    "bytes": 1206
  },
  "receipt": "strict single-hunk exact-offset apply/reverse recovered all bytes; no git invocation, no compile/run",
  "ctx": [
    "316",
    "9",
    "316",
    "16"
  ],
  "counts": {
    "added": 10,
    "removed": 3
  }
}
Actual original UTF-8 bytes fetched at commit and verified Git blob SHA1 from length-prefixed exact bytes. SHA256 implementation checked with standard abc digest. The strict unified-hunk check verifies header offsets/counts and full removed/context bytes, with NO search/fuzz; forward output equals candidate and inverse equals original. Not a git apply subprocess, not a native test, no compile or product execution, no repository mutation/upload.

## Proof
gantt.rs at original blob 0fa982023060e3cbbd503b43a37cec89f55867fa, lines 295–325, creates Canvas with no merge (300), writes label and computes (start,end) (313–314). Milestone/equal bypass writes identical one diamond (315–318); unchanged. For other rows it paints the entire track faint, then overwrites inclusive [start,end] with the same nonblank glyph and task style. For 0 <= start < end < chart_width, prefix [0,start) and suffix [end+1,chart_width) plus unchanged active loop form a disjoint partition of full track. The only removed writes are definitely superseded cells. Each row is distinct by monotonically increasing body count. Label writes, axes, section/title and task state all unchanged. Both faint and active use set with attributes 0. Task's public typed state can itself be TrackFaint, still same final cells. Canvas core/canvas.rs blob 0947417a58a5442dc8f06d485fc056bc6dc7480d lines 47–57 constructor stores merge argument unchanged, width/height nonnegative and area <= 250000; 71–72 set passes 0 and true; 83–104 clips first, constructs owned glyph String, uses incoming cell directly when merge=None, then row_ends max(x+1) for nonblank. Since every chart position still receives a nonblank glyph and a row is not rendered while draw is synchronous, final rows and row_ends invariant under moving suffix ahead of the active writes. No observer or callbacks between set calls; bounds and glyph/style/attributes identical. The direct typed Diagram API accepts invalid floats, offsets may saturate to i32 via core/geometry.rs blob 8bcf373311207dfd41f712f879c099506d78b897 lines 343–346. Guard rejects offset inversion, negative start, and end >= chart_width: before=0..chart_width and after=0..0 preserve exact old faint calls, then original inclusive active call sequence untouched. For valid guard chart_width is 24..64; end+1 is safe. No arithmetic is introduced for invalid offsets; existing chart geometry/offset arithmetic and error conditions are retained. No change to input sanitization, output quality or storage.

Actual render.rs blob 5ee90771f32d5e756664c31366d3b6d5ac0f3781 lines 57–69, 72–75, 130–133, 197–208: normal render detects Gantt and uses parse/draw/gantt_lines; width caps at120; final runs depend on cell styles and content. Parser lines 70–155 accepts repeated no-id tasks (125–130, 147–150) and rejects inverted parsed dates; 184–196 handles default calendar dates. Producer fixture: 'gantt\n' followed by 2048 copies of 'Task: 2026-01-01, 2026-01-31\n', no title/sections, width120. Actual calendar span >1; normalized endpoints 0 and 63, label width4, chart width64, canvas70×2050=143500 cells, below 250000 cap. So faint+active track writes 2048×128=262144 -> 2048×64=131072; exactly 131072 superseded glyph String constructions/source cell assignments eliminated (logical glyph bytes 393216; allocator calls and CPU have NOT been measured, no RSS/PSS or peak claim; grid retained count unchanged). For width24 full-span fixture 49152 superseded writes; short active spans remove only their inclusive length. Not app speed or actual heap savings.

## Frozen ordinary controls and acceptance gate
Native A/B at exact base and same dependencies with identical render width; compare native Grid rows() (glyph/style/attributes), all rows, plain/trimmed rendered output and Run fields. Rendered::Code/Syntax/partial prefix exact. Direct typed Diagram fixtures also test same row ends through all Trim modes. Cases: empty and section-only; title/axis/Unicode combining and double-width labels; ordinary one task with short span padded by long reference tasks; one-cell rounded/equal and milestone; two-cell span at both chart ends; centered two-cell span; full and partial bars at chart widths 24/64; mixed task/active/done/critical; equal start/end; typed inverted interval in chart (add valid anchor range), out-of-range positive/negative offsets via malformed typed entries, NaN/infinity only with bounded chosen offsets (no billion-iteration adversarial range); typed state TrackFaint; parser invalid dates/duplicate ids and streamed incomplete line; exact limit and over-limit Canvas rejected. Stress 2048 tasks full width and 2048 short bars against anchors, plus widths 24/64. Ordinary controls mandatory one/milestone/two-cell/section-only including A/A baseline, paired CPU/wall, native allocation counting, profiler and late drop. Do not claim phase GO unless timing and heap measures and actual native parity pass; measure whether branch and Chain overhead worsens ordinary tiny charts. Keep Grid memory shape, no new public APIs. Whole-app FPS/PSS not implied.

Independent source-only review confirmed exact original/candidate/patch hashes and strict reverse, actual stock producer, partition and row-end invariants. Native and measurement HOLD. Local stand reset; no current exact toolchain/locked dependency closure. Do not count as accepted or add speculative timing/heap claims.
