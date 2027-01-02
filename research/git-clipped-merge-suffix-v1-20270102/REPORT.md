# Local graph layout: coalesce exact clipped merge suffixes without suppressing child bend

SOURCE GO / native+performance HOLD. Proteus-harness/Proteus-desktop-extensions base 7d8670ebdbdefbab326f9bac4c214ce446e99bb3; AGENTS {"root_blob":"0b60c1cd54503b7dcfc8ff313a39a32ea2e43877","package_and_src":"Both packages/git/AGENTS.md and packages/git/src/AGENTS.md returned 404 at exact HEAD.","future_test":"cargo test --locked -p extension-git"}. [{"path":"packages/git/src/graph.rs","blob":"65b1afa56484fe870da2ee72e39fd90df716d4d9","old_bytes":26099,"old_sha256":"27093835185416772752536760ec4fa8cdb45bc8930b6035a6b76d5720a31f29","new_bytes":31803,"new_sha256":"63574727a1017733a03de8b63e950934bc1fa0f0eedbbed95e6c59bc0cc99278","patch_bytes":7963,"patch_sha256":"81e0dffa00182c28009a374abce434ffe1cccfc858b6c95eb8902d37216a9d7c","added":128,"removed":2}]. Five strict reverse/forward hunks independently verified.

- Original finish_clipped_line shares only Lane::First suffixes. A clipped Lane::Merge always walks its complete row range. For qualifying new branch, column >= LANES-1 and either parent >= LANES-1 or start+1 < parent.last_commit_end. Existing middle is parent if start+1 >= last_commit_end, otherwise column. In either admitted case display_lane(middle) is exactly LANES-1; nonadmitted merge remains old path.
- At row start, a merge bend writes down(start) from the actual child dot lane and up(start+1) using the original middle/destination; keep this row unconditionally by stop >= start+1. For row r in [start+1,end), old geometry writes down(r) clipped->clipped and up(r+1) clipped->clipped except final up(end) clipped->display_lane(parent). This equals the suffix covered by clipped first-parent lines of the same color and destination. For bottom finishing, all parent=column clipped, so equal visible destination; for Graph.add, all lines have the same actual parent lane.
- Existing covered_from carries one earliest fully materialized straight suffix per palette color for that specific destination, local only within one Graph.add or Graph.finish. New merge shares exactly this invariant using key color=lane_color(parent), starts at first_straight=start+1; no previously unseen bend skipped. stop=max(previous coverage start,first_straight), new coverage=min(previous coverage start,first_straight). If old cover starts later, draw the missing exact prefix to that row with unchanged end and destination, not a synthetic end; if earlier, only bend row is visited. Merging with previously processed First remains safe and First truncates only exact already covered suffix. No segment can be newly omitted: put is insertion-ordered and checks exact Segment equality, so all skipped puts would be duplicates of earlier puts. Relative ordering of distinct segment entries preserved.
- Original palette allocation order remains: branch calls lane_color(parent) immediately before finish_line_until repeats lookup; no callbacks, and lane_color depends only on palette and next_color, not active lane. Second call sees assigned palette and advances no color. Active line clears once in unchanged std::mem::take. All logical full-width lanes, parent routing, vacancy index and color assignment otherwise untouched.
- Single-row merge start+1==end, low visible straight middle, unclipped column, and all First paths use old behavior. No new production heap allocations or retained cache. Ordinary extra branch and clipped branch extra palette lookup need actual release controls; no present CPU/PSS/FPS claim.
Independent peer verified actual decoded local Log route, mandatory bend and up(start+1), clipped suffix matches ordered Segment dedup and same destination, same palette assignment, low-middle/direct/adjacent first paths unchanged. No Git execution or network. Ordinary extra branch/palette lookup needs native control.

{
  "open_fixture": {
    "rows": 512,
    "unique_parents": 512,
    "old_line_row_visits": 262144,
    "new_line_row_visits": 36793,
    "saved_line_row_visits": 225351,
    "reason": "63 low lanes each walk 512 rows, first clipped lane of each of 8 palette colors walks 512, remaining 441 clipped merges draw mandatory bend only. Existing visible clipping and palette unchanged."
  },
  "closed_fixture": {
    "main_merge_commits": 512,
    "destination_row": 513,
    "old_line_row_visits": 132353,
    "new_line_row_visits": 31328,
    "saved_line_row_visits": 101025,
    "reason": "512 merges each with two distinct parent IDs, one common parent held open while main lane commits advance. All clipped merge middles remain clipped (last_commit_end > each start+1). First 63 low/initial clipped lines walk their spans, remaining449 draw bend only; all513 ordinary adjacent first-parent edges unchanged."
  },
  "caveat": "Source row-visit counts derived, not CPU or allocation measurement. Dense/wide real history incidence is unknown. Output row count, graph topology and memory retained are not reduced."
}
- Reference original algorithm keeps existing first-parent clipping but disables new merge clipping with cfg(test) flag. Compare every Row including exact ordered up/down segments and dot/palette against actual Log::graph_rows in fresh decoded history. Exact old/new counter assertions for open and closed 512-lane fixtures.
- Additional mixed fixture closes/reuses clipped lanes 63/64 before bottom, creates new first/merge paths alongside older higher lanes and 96 ordinary open first-parent paths, then compares exact geometry and verifies some saved work. Direct-low-parent and ordinary widths 2/64/128 retain equal visits. Existing tests cover adjacent bend, clipped dot, full-width parent semantics, palette and first-parent suffixes.
- Independent reviewer should specifically verify shorter prior suffix followed by longer prefix, merge then First and First then merge sharing color with low/common or clipped destination, last-row up beyond bottom, starts adjacent to destination, old reference flag and test arithmetic; native extension-git tests and actual graph widget output equality. Benchmark ordinary small/linear and dense visible/clipped adverse controls, open and closed wide graphs, mixed lanes and late cleanup. No acceptance unless release CPU benefit and no regression.
No measured CPU/RAM, no build/run/app main/pin changes. Draft only.