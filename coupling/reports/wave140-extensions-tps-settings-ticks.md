# TPS: stop the running-sample timer when only settings remain

Base: Proteus-desktop-extensions `ae71d632df28529516de7e886ac72f80bac494a1`. Reviewed the ready inventory through Dot `9a08117da918a3994897bcf5050d367da42c39fa`. This changes only the native TPS package. It does not change the SDK scheduler, wire protocol, model filters or polling period.

The badge and popup refresh a running session's sample every two seconds. If the last one was closed or rebound while the settings page stayed open, that page returned before updating the old timer. Once its deadline expired, TPS requested another tick every 50 ms, repeatedly rebuilding and emitting the same settings tree without obtaining a new sample.

Settings now consult the SDK's existing current-session view registry, without allocating a second registry. They disarm the running flag if no sampling view remains, and don't emit their static tree for a sampling tick. Explicit page renders, state/settings updates and actions still render normally. A rebind to settings disarms immediately; if the last popup is **closed**, one already scheduled wake may be needed to notice its absence, but it emits no frame and is not renewed. Reopening a sample view reads current session state again and, when due, obtains a fresh sample.

## Verification

- Direct Rust 1.95.0, `-Dwarnings`, exact package and unmodified native SDK. Unit tests: stock and patched **10/10** each. Existing separate-process tests **2/2**; patched **3/3**. The new regression alone on the stock binary failed on the unsolicited settings frame; it passes on the patched binary.
- Real protocol-4 stdio processes against a loopback synthetic usage API, no live model. In a 2.75 s interval starting after the first page frame, stock emitted **16 vs 0** extra byte-identical page frames after close, and **16 vs 0** after rebinding the same ID to settings. One GET before reopen in all four cases; reopening the popup immediately fetched and showed the second sample. Counts on stock vary by one with scheduling.
- With a second badge retained, holding and then releasing its second HTTP response produced the correct 200 TPS sample in both versions (two GETs).
- Two sessions in the same native process: A retained only settings, B retained its popup. A's extra frames **15 → 0**; B still polled and showed its own second result, A received its own result on reopening. Two GETs per session including reopen.
- Forward and reverse `git apply --check --whitespace=error-all` pass at the pinned source. No whole-workspace build, Desktop, GPU, CPU usage, FPS, PSS or real model benchmark.
