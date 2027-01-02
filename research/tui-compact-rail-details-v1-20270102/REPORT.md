# TUI compact rail detail demand V1: SOURCE GO, native/performance HOLD
Live Proteus-harness/Proteus-tui branch proteus base 27ce6da4fce8441bf6b4a56fea8926b9773da2f7 confirmed through branch commit. Only applicable AGENTS packages/cli-rs/AGENTS.md e70a46b3e8907b472a6594868efb447192146d12 (recursive tree). No tool/agent/security/IPC paths. One private standalone product file; no pins, dependencies, public APIs, runtime/tool/permission adjustments.

Exact candidate: {
  "path": "packages/cli-rs/crates/tui/src/tabs/rail.rs",
  "base": "27ce6da4fce8441bf6b4a56fea8926b9773da2f7",
  "a": {
    "digest": "aa8f9385db15f1039c194f046187613210d05eab22013c70702d4e13eb4bb6cd",
    "bytes": 40047,
    "blob": "e262a4b71ffe46905c750f7c542557b8f23ff6e0"
  },
  "b": {
    "digest": "b99510e2fc579c1cf41bcb11e7ab52dc32ddcdd1a7dd8fc8e850d116d0c1d424",
    "bytes": 40285,
    "blob": "a636316b3c5351d01f19c815aec25f3c59f272e1"
  },
  "patch": {
    "digest": "91a6e1d44d8a2393bfc456be46ed519c915c767f604a7041328cab56e7c3cdea",
    "bytes": 3142
  },
  "hunks": 5
}
Computed original Git blob from exact connector bytes, true original SHA from GitHub equal. Forward/reverse replay uses all five unified hunks at stated offsets with exact preimage/context and counts, no fuzzy matching/search; candidate round trip equals original bytes. No git subprocess, no compile/run/publish.

## Why source GO
rail.rs 427–455 calculates compact before gathering items; Rail::compact(244–246) is width < u32::from(SESSION_TABS_COMPACT_BREAKPOINT), frame/layout.rs blob bd6be3f4b998554a487c8126ddaf02b7bf40d5d2 line5 constant 12. The same compact boolean governs render. Rail::items (306–320) only caller 447, iterates all tabs to build Item including owned title and detail. Original session_text (395–424) always creates detail for every present session: Location::from directory + optional workspace, lookups, project name/base, branch/default, worktree and model::detail output. The compact drawing path 534–579 uses title for glyph and status, color, marker, hit row; always continues at 578, so detail never read. Full path detail at728 is unchanged. The tooltip is its own Component::paint (40–63): finds hovered tab, reads fresh session_text(store,tab), clips title/detail and paints both. No other session_text caller (50 and313) and items caller (447 only), no other Item.detail access. New bool include_detail true for tooltip and full width; false for compact rail only; original session lookup and display_title still called before branch. Missing state session returns same original fallback title via model::Tab::display_title (tabs/model.rs e913dffb5633095bbe83948d2b3b6214782af6b4 lines28–30). Original missing detail empty String remains empty; no new cache. Status selection/glows, preview order, titles existing per-tab memo, marker animation, pulses, hit rows, scroll/reveal logic, tooltip state/hover and width transitions untouched; branch depends *only* on original paint boolean. Full and tooltip path preserves original lookup/format order including canonical=="/", project name empty/None, absent location, branches/worktree conditions and glyph truncation.

Store read proof: store/src/location.rs c593a161d83d76c16fd1f4b4cdb168d6ab6bc200 Location::from(&LocationRef) clones directory/workspace strings, From<&LocationPublicRef> clones directory; location(&self, Option<&Location>) returns self.locations.get (pure borrowed lookup); store/src/projects.rs 72cb3c92b385ad5eb2ab5121ca3a1dcca2524991 lines26–28 project(&self) returns self.projects.get; no mutating or lazy fetch calls in detail. model::detail47–54 allocates composed "{project} ⎇ {branch}" if worktree branch differs, branch.to_owned() if empty project, else project.to_owned(). Any absent or empty values continue through exact previous path where needed. No new Store borrow or request.

Compact rail is actual normal screen path: TUI tests/all/tabs.rs 457d298d82fb8a8880bd8ee6adf933c469a0017b lines764–859 drag full rail to5/6, width resize, tooltip hiding/return/follow scroll. Existing 861+ vertical overflow and 720+ title marquee. Tabs model apply_open83–87 appends without an open-tab count cap; closed/history cap different. No evidence of common huge open-tab counts, so don't claim global win. Prior notes and DOT PR search for rail/marquee no known overlapping candidate.

## Logical arithmetic only
For N present sessions with nonempty location directory/project name and resulting label, stock detail projections N -> 0 in compact per paint; two store lookups N each -> 0; directory clone + project name + final detail String (3N logical nonempty owner creations) removed, plus optional workspace clone. For 512 such tabs, 512 projections, 1024 lookups, 1536 nonempty string owners removed; detail strings retained until paint ends 512 -> 0 (not Item field footprint, still a String with zero capacity). Missing sessions had no detail work anyway; no pretend allocation savings. Full and tooltip unchanged, except one predictable include_detail branch. No measured allocations, RSS/PSS or CPU. Actual tab counts and names vary; lower bound is conditional on fixture. No global/fps claim.

## Required controls
At exact same stock commit/deps test synthetic state only. Include active and inactive sessions with title present, tab fallback title, default title, missing session; compact/full width 11/12 exact threshold plus normal 5/6/41/50; resizing narrow->wide->narrow; tooltip hover fresh project/worktree branch updates, hidden while press/drag, return, leave, scroll to other tab, head/tail gaps; canonical "/" basename vs stored project name, missing/empty name, default branch, different worktree branch, missing VCS/location, Unicode and long detail; tabs new button, drag preview, selected/index and hit/scroll behavior; animated & animations off, status busy/unread and marker fade timing identical, pulse retention and late cleanup unchanged. Freeze screen cell + style/color snapshots and event/hit behavior, compare native tests/all/tabs.rs above and the existing synthetic mounted harness. For source witness instrument identical A and B with test-only detail-projection count, assert positive A/A N for compact (tooltip separately +1), B compact0, fullN and tooltip+1 both. Compare A/A and A/B independently linked release on actual 1/8/128/512 tabs, repeated native compact paint with real project name/branch data as well as full/missing/short ordinary controls. Record CPU/wall and requested allocation counts/bytes, retained/peak and late drops separately, A/A noise; no claims before native gate. A future full-rail offscreen detail skip would need separate viewport/tooltip/paint-order proof and measurement; not bundled here.

Independent source review verified the pinned source files and all five strict hunks/reverse, same compact width<12, tooltip always requests current detail, no skipped getter side effects. Source arithmetic only; no stock tab-frequency or measured allocations. Native/ordinary and measurement HOLD due exact pinned graph unavailable. Do not count or merge.
