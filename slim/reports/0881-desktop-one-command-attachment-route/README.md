# ARCH183 Desktop: one attachment lookup for a session command route

A queued setting command used a private callback adapter to find the current context of a live surface, then looked the surface up again to obtain the Host. Resolve the context and Host from the same Attached record after the same view-liveness check, using unchanged Attached::host_in. A live attachment still supplies its destination Host before the new window publishes its Scope; a present Scope is preferred. A vanished/dead view cannot fall back to a different surface in the old window. Context-only commands continue to name their explicit Scope.

Dispatch and completion still resolve independently, so a move while a request is in flight follows the destination when delivering the result. The precise session, generation, queue size/bytes/FIFO checks, serialized values, response IDs/contexts and applied config handling stay byte-for-byte unchanged. No change to view lifecycle, command permissions, request ACKs, profile settings or drafts.

Net **−12 production lines / −396 bytes** and one private adapter removed. The real route executed in the fixture uses **2 → 1 view-registry lookups** per live route resolution; no whole-app latency, clocks, CPU/PSS or GPU claim. Including retirement of the old isolated adapter test, −43 lines / −1554 bytes. Its user-facing cases are exercised against the actual route and queue in the accompanying deterministic fixture; the existing native queue-bounds test remains unchanged.

## Proof

* Rust 1.100.1 exact extracted Setting::route, runtime set_session/next_setting and Attached::host_in. Same real SessionSettingUpdate and ConfigSummary DTO sources as the tested Core pin. APis, view handles, task scheduling and chat callbacks were typed doubles; actual accept/dispatch implementations were byte-for-byte identical across all six variants. No live plugin, GPUI window, live Core, shell/tool operation or network.
* **7/7 per variant**, **640 byte-identical routed command scenarios per variant** at SHA256 2a71dd785545a14ac75eca1e69a918e1ca1b8bf882ec420338656383058736d7. Includes moves before queued dispatch and before pending completion, fallback without destination Scope, destination Scope priority, closed/dead attachment, context-only request, foreign session, stale process generation, refusal text/correlation, original serialized settings, 32-request and 8-MiB bounds. Six compiling negative UI/route mutations rejected in the fixture. Native GPUI queue test was not run.
* Same patch strictly applied and reversed on current, archived stock and exact full historical stack (97 Desktop-targeted entries through #0879); rustfmt checked. Optional R18 commutes. Original trees and all remotes unchanged.
* The fixture sources are make.py, host.rs and matrix.rs. This published make.py takes the fixture root as its second argument; the other sources were not changed.

| Base | Before tree | After tree |
|---|---|---|
| Current Desktop 60b0612f74337388fe4d42dd172a5083cd7d6db6 | 533ca65d278b52f9e08f4aeec408af3a7e9cf884 | a18457b493052fe823cb9dd66b05472d3b3b2fa9 |
| Archived stock Desktop 8814d334d39484e34da734d324d1e34ff415cc53 | b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 | a3228446adb155be2df4014947fd7f5fb160ee76 |
| Exact archive Dot 28551b2011e79615255324650a44be8459c90286 through #0879 | 3fefb415e590876a3db13502af3829a622f5cbac | 99ebcfd0beb32772b37789a71ed4419492bf54ba |
