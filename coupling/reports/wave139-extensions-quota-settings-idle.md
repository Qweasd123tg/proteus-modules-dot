# Quota: stop idle redraws when only static settings are open

Source: Proteus-desktop-extensions `ae71d632df28529516de7e886ac72f80bac494a1`; dedup checkpoint `5f9c1d41342004909a92a31045da9f2aaa7dea84`.

The quota badge and popup can complete a pending quota read; the settings page and preview cannot. When the last live consumer closed or changed to a settings page before the response arrived, the pending call kept the 50 ms completion timer active. Each tick found the reply ready and sent the same settings tree again, but the page did not consume the result. The unnecessary work was **repeated protocol frames, not repeated network requests**.

Quota now tracks only mounted badge/popup view IDs in its existing per-session instance and supplies no timer when that set is empty. Closing and same-ID surface changes both update the set; model resets preserve mounted consumers. An already-started call is neither canceled nor repeated when the last consumer disappears. Reopening a consumer can use that result. Active quotas retain the original retry interval, 60-second freshness deadline, in-flight bounds and session-wide completion policy. Ordinary explicit and settings renders still work. This patch does not change the SDK, Desktop, wire schema or provider behavior.

## Evidence

- Stock native tests, real Rust 1.95.0, pinned SDK, warnings denied: **16/16** quota unit tests both before and after. Actual process + loopback HTTP suite: **9/9 before, 10/10 after**. New regression applied to the original binary was **RED** (unexpected settings frame in the no-frame window after the pending GET completed), **GREEN** on the patched binary. After #0545: clean application and **16/16 + 10/10**.
- Separate paired uninstrumented protocol-4 processes, held local GET, deterministic release. During a 660 ms observation window, after explicit close of the last popup with settings still open: **13 → 0** unsolicited byte-equivalent settings frames. Same view ID re-bound from popup to settings: **13 → 0** on the recorded paired run. Both used exactly **one** GET; reopening displayed the original response without a second GET.
- With a second popup still mounted in the same session, it consumed the pending response and a subsequent explicit refresh performed exactly one new GET on both builds. With **two independent sessions** sharing the process, settings-only A emitted **13 → 0** extra frames in 660 ms while B correctly displayed its own result; A later reopened with its own result. Exactly one GET per session, both builds.
- Forward/reverse `git apply --check --whitespace=error-all` and pinned rustfmt check passed. Counts are extension-level wire observations against synthetic local replies, not GPU frames, actual provider load, or a CPU/power benchmark.
