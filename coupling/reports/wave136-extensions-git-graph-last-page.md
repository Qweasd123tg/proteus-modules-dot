# Git graph: a late More action must stop at the known final page

Source: Proteus-desktop-extensions `ae71d632df28529516de7e886ac72f80bac494a1`; compared against Dot `6c4dfd28eda776f7fed487beeb634aef2a5a0e7e`.

The all-refs graph hid its “Load more” button when the most recent reply said `has_more:false`, but the action handler still fetched the next offset. An already queued second click could therefore hit a slow or unavailable endpoint and display an error in an otherwise complete, usable document. The guard now respects the final-page marker for all-refs reads too. Ordinary branch history keeps its additional HEAD checks; no paging format, fetch limits, graph layout, mutating Git operation or permission changed. A graph rebuilt after ref changes starts at page zero normally.

**Verified**

- Real Git extension package at the pinned code, direct Rust 1.95.0, SDK and HTTP dependencies, warnings denied: **81/81 before; 82/82 after**. New regression, transplanted onto the baseline, **RED** (3 log GETs vs 2 expected), **GREEN** after. No real Git repository or command was used.
- Separate pair of uninstrumented protocol-4 extension binaries against a synthetic loopback server. Page zero announced a second page; rendering it removed the button. Three late protocol actions then arrived. Before: unnecessary `GET /workspace/log?…skip=2…`; an HTTP 503 from this retired offset was displayed in the two-row graph. The SDK coalesced the repeated GET in its short response cache, so this is **one** unnecessary request, not three. After: no late GET or error; all late actions acknowledged with the same completed graph. Changing the fixture refs revision and explicitly refreshing after the SDK cache window still reloaded page zero and showed the new head on both builds.
- Before/after observed skip offsets (initial, final, three late actions, refresh): **[0, 1, 2, 0] → [0, 1, 0]**. Complete widget trees for initial, legitimate final, and refreshed pages were equal. No GUI, FPS, application-wide speed or failure-rate claims. Patch passed both direct and reverse whitespace-checked application.
