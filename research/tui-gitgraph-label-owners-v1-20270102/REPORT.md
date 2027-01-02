# TUI GitGraph borrowed label V1 — SOURCE GO, native/performance HOLD
Live Proteus-harness/Proteus-tui proteus 27ce6da4fce8441bf6b4a56fea8926b9773da2f7 checked through branch commit. Applicable packages/cli-rs/AGENTS.md e70a46b3e8907b472a6594868efb447192146d12 only under recursive tree. Pure diagram rendering. No tool/agent/security/IPC paths, no dependency/pin/public API or other Mermaid patch changes. Prior notes and DOT PR search gitgraph/GitGraph/gitgraph.rs had no overlap (search visibility caveat).

Exact identity: {
  "base": "27ce6da4fce8441bf6b4a56fea8926b9773da2f7",
  "path": "packages/cli-rs/crates/mermaid/src/gitgraph.rs",
  "original": {
    "blob": "1c970c0b2a4557b1ab12a47a03dc89e0a9751326",
    "digest": "9b8cfbbaf16827536cdcf3d5f7fec09307c78d98d732a5903de830aa700158d8",
    "bytes": 19449
  },
  "patched": {
    "blob": "1e06c12341cddd119d10d11810677ccd46ede6ec",
    "digest": "d23632dcabbce421268e9db2d8d7309c278680e74ee834bb3fe822467af86a8b",
    "bytes": 19983
  },
  "patch": {
    "digest": "1aff5cdba6fb2a2aa544c0622d37189adbbb5c21f925bcda32ec1d20156f7fe4",
    "bytes": 3373
  },
  "hunks": [
    "@@ -1,4 +1,5 @@",
    "@@ -380,7 +381,35 @@",
    "@@ -411,20 +440,14 @@",
    "@@ -478,7 +501,7 @@"
  ]
}
Patch note: /agent_notes/proteus-tui-gitgraph-label-owners-v1-20270102.patch. Verified fetched exact preimage Git blob SHA1 and SHA256, strict four unified hunks at stated offsets with full context/counts no search/fuzz; forward candidate and reverse recovered bytes. No git subprocess, compile/run or publication.

## Exact stock path and output
Mermaid gitgraph.rs 383–485 draw constructs heads map from diagram.branches in vector order (408–413). Original label closure414–425 clones commit.message or commit.id, clones/formats each branch head and tag String into Vec<String>, joins with one space, then format(subject + 2 blanks + joined) if decorations nonempty. Calls once per commit in max label width427 and once per commit drawing grid.text481. New private commit_label returns Cow::Borrowed original subject exactly when names and tags empty; no allocation or owner for those calls. Otherwise allocates one capacity-sized temporary String; starts subject plus one space; each name then tag appended as " ["+value+"]" ⇒ first decoration receives two spaces, every later one space, exactly original bytes. Empty subject preserves two leading spaces, empty names/tags preserve "[]", repeated name/tag and their order unchanged. message Some("") remains empty (not id fallback); missing message still borrows id. No trimming, escaping, normalization, new validation or changed branch/head map. New exact capacity formula subject.len()+1+sum(value.len()+3), using saturating addition only: for any label stock can successfully construct, its final byte length fits String and all nonnegative intermediate sums fit, thus new requested capacity is exactly that length and cannot introduce overflow panic. If an impossible enormous typed label cannot fit String, neither old format/join nor new String can represent it; do not claim identical allocator failure timing or OOM behavior. No unchecked addition or extra limit. Normal label is borrowed; decorated label owner remains ephemeral at each original call (not cached between measuring and printing); one temporary output only. No extra retained capacity or model copy. Same measurement uses core/text.rs width on entire constructed label; no additive Unicode-width assumption. Same print uses Canvas::text full label, merge none, final rows unchanged. Unicode combining marks/zero-width/emoji interactions across spaces/brackets remain exactly as earlier. Geometry, spans, fork/merge ordering, parent lookup, branch color, commit glyph, row ends, SizeError dimensions unchanged. This does not optimize branch scan; canvas area caps branch×commit work and sparse active-set bookkeeping has cost/order risk, parked separately.

Actual producer: render.rs blob5ee90771f32d5e756664c31366d3b6d5ac0f3781 135–138 normal render parses gitgraph, draws, then gitgraph_lines. Parser gitgraph.rs 69–250 handles commit id/msg/tag/type or shorthand, repeated tags, branch order, merge, generated IDs. Fixture "gitGraph\n" then 2048 copies of 'commit msg:"<64 ASCII chars>"\n' with no explicit IDs, no tags/branches; generated IDs unique, single main branch head is last only. 2047 undecorated commits (each width and paint): 4094 logical nonempty subject String clones/owners eliminated, exact 4094×64=262016 cloned bytes. Last label includes "  [main]" length72; graph_width1+gap2+label72=75, height2048; area153600 <= Canvas limit250000 (core/canvas.rs blob0947417a58a5442dc8f06d485fc056bc6dc7480d lines3,47–50). Decorated path also avoids original per-decoration clone/format, Vec and join. Example all 2048 tagged: 4096 label calls; at least subject and tag temporary owner on each old call, new exactly one output allocation when labels nonempty. Logical operations only, no measured allocator/CPU/heap/RSS/PSS/FPS. Typical diagram sizes and occurrence unknown. No global claim.

## Native fixture and ordinary gate
Stock opencode-mermaid package tests/all/main.rs (ed69b095b904f9cf972f638de86c96632c1c100a), existing full native TS oracle tests/all/oracle.rs ec9baa1d187542d0a462885a5885de1f9bfafac4 with MERMAID_ONLY=gitgraph, plus existing markdown/fence integration. Add identical test-only fixture to A and B preserving raw grid width/height/rows and all glyph/style/attribute values; compare native Rendered enum, lines and exact Run text/fg/bg attrs and sequence, TRIM_NONE/BOTH/BOTTOM + top-only observation of row ends. For helper-only parity compare old exact format to new Cow.as_ref, explicitly assert Cow::Borrowed for undecorated and owned for decorations. Cases: empty diagram, one commit/id-only final head; Some("") message; no head typed, no tag, one/multiple tags including repeated, empty tag, branch name with brackets/spaces, multiple branches pointing at same commit in vector order, branch explicit order, merge/reverse/highlight; Unicode combining marks adjacent to separator and brackets, leading combining, ZWJ emoji, variation selector, wide CJK, tabs/newlines/controls through typed Diagram, exact empty names/HEAD values where typed object valid; malformed parser duplicate IDs/unsupported attrs, invalid direct typed branch layouts only where baseline returns ordinary SizeError (do not create huge loop/panic fixture). 1/8/128/2048 plain and tagged/mixed (one tag each, bounded width), cap boundary area near250000 and overflow Rendered::Code, syntax prefix incomplete line. Compare label widths of full concatenated bytes rather than sum. Native A/A (positive ordinary stock subject-owner count) first, independently linked release A/B with identical preimages, exact allocator requests and live requested peak/late drop count in separate counting binary; actual draw phase and full render separately, CPU/wall and A/A noise, branch-mixed ordinary controls to detect extra capacity pass overhead; decorated many tags measure two traversal visits vs old multiple allocations. No native measurements or execution performed. CARGO_BUILD_JOBS=1 if later authorized. Acceptance HOLD until peer, actual native parity and measured solid gain on real workloads.


Independent SOURCE GO: exact four hunks and raw source/report identities matched, Cow borrow only immutable subject, exact decorations and UTF-8 whole width and Grid::text; no escaping owner, no valid-output arithmetic change. 4094 logical copies, not measured. Native/ordinary decorated capacity prepass controls HOLD.