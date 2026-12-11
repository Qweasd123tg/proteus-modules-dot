# Release drag-hit-test entries with truly closed, loaded document tabs

Desktop base `9b15dcc52eb2b99ae7720e26ad57788f4e3c9469`. Replacement for the uncounted W280 candidate, not an additional optimization to stack after it.

Every normal tab prepaint records its ID and rectangle in the window's drag hit-test table. Until a drag ended, closing or replacing loaded file/extension documents dropped their views but left the table growing. A leaving animation does not re-register the tab: bar.rs draws the shrinking tab via render_tab rather than strip_tab. Keep the existing loaded-document retention check, but when it drops a view, remove that ID's hit-test slot unless another area still has the tab. Save current layout to ChatSpaces immediately before checking; otherwise a just-closed active entry would incorrectly keep itself. No extra geometry work on focus, panes moving, or a render; no temporary global hash set, new API, second pass, or coupling to the motion module. The previous W280 candidate should not be published.

## Reproduction

`python3 verify.py`: native pinned proteus_tabs and exact old/new Desktop retention statements and candidate geometry removal, lightweight mock document handles, integer rect stamps, no GPUI run. Before/after outputs: validation.txt. Linux Rust 1.95.

* 512 explicit document closes, one neighbor (long synthetic IDs): retained geometry 513→1 entries, **201632→14 live key bytes**; 512 reopen records kept.
* 4096 consecutive preview document replacements: **4097→2 entries, 568244→149 live key bytes**.
* 2048 normal focus switches plus a cross-pane split and move: **zero added global membership queries**; the existing guard short-circuits on retained documents. Real ChatSpaces with duplicate ID across active/parked areas preserves its stamp. Last owner losing the tab in the availability prefilter releases it; newly reopened view records new geometry, its neighbor stays unchanged.
* No changes to the window selection, active/parked chats, lifecycle of extensions, permission checks, persisted layout, close animations, cross-window ownership. The affected paths are loaded documents removed via update_tabs; this does not collect chat-only keys, never-built tabs or every exceptional removal path. This measures string capacity only, not HashMap bucket capacity, full Desktop PSS/RSS, or frame rate. A removal can check other areas once; no speedup claim.
* `git apply --check --whitespace=error-all` and formatting pass. No GUI/full workspace build.
