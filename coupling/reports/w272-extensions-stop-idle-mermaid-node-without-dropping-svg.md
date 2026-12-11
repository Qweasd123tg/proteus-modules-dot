# W272: do not keep Node alive just to read a completed Mermaid diagram

Extensions baseline 71eb9807fb749508747f69b13ad947db4edf323d; Dot 510a3df5496ecc8bcdea71b59b39e8fd763f3942. ready.patch SHA-256 34304e94ddb99d7377d8118ca96b5cad91d7723799d3faa3b797a30dcfa9c9ef. No source repo writes. Independently applies (git apply --check --whitespace=error). Not the previously fixed invalid-view/fallback ownership bug.

A valid diagram kept its shared Node child alive as long as any successful view remained mounted, even if all future reads could use the SVG cache. Use the existing SDK deadline facility (no extra thread and no periodic redraw) to reap the child after 45 seconds since its last actual computation. Retain read-only SVGs, cache keys, and owners, including views shared by multiple sessions. A cache hit does not spawn or refresh the worker. Its next cache miss starts Node on demand. Last-view close and process exit retain the stricter immediate cleanup. SDK polling is server-gated and excludes isolated previews; no claim for preview-only or no-server hosts.

## Native check
Real Rust extension plus actual Node v24.24.0 with bundled Pele. Two simultaneously mounted Content views of the same diagram; small synthetic payload over standard I/O. No network request or user profile. Before/after extension processes run side by side, warm their worker, then remain idle with views open for 47 seconds with no redraw. Sample Linux smaps_rollup of that extension and its direct child (not Proteus Desktop or Core). Single A/B pair. See probe.py and probe.log. Raw KiB:

| state | before: Rust + Node | after: Rust + Node |
|---|---:|---:|
| warm | 1956 + 29030 | 1984 + 29178 |
| idle | 1958 + 37210 = 39168 | 1988, child absent |

Difference ~36.3 MiB extension subtree in this pair. Shared pages are apportioned among running processes and may move when the peer's Node exits; don't read this as invariant whole-application savings. Without Mermaid or after all its views close, this change saves no idle worker. The exact output hashes of the original and changed SVG matched. Reusing the cached diagram after expiry did not start Node or redraw on its own. Changing the second diagram restarted once, then closing both removed the last child. The post-idle cache miss was 5.3 ms baseline vs 139.7 ms candidate in this one pair; that ~134 ms is the tradeoff, not a speedup. The expiry is a policy threshold, not an optimal value derived from user traces.

14 renderer unit tests + 3 native process/Node wire tests + 16 JS tests pass (test.log, js-test.log). Includes deterministic expiry test with real subprocess, continued ownership/exact cached Arc, no redraw, and existing multi-session/last-close failure/EOF gates. Full GUI, GPU and portable not run.
