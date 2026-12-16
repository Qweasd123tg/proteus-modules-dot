# Reuse the OpenTUI header bytes already checked during preparation

Patch `0090-tui-reuse-verified-opentui-header.patch`, SHA-256
`f1fd411d20494bb329d58a30fb692abd3c7c23092ca1343e40afc8a32d084b76`.
TUI base `b7cc2a1bac9ca7bf7f1a21b09c254a72752a9a89` with the earlier
OpenTUI warm-cache patch applied: exact tree
`97db7ab9de88d6b6b2d48e0b5528a1e035e1d86a`.
Full Git apply/reverse checked at `4d566a7cae669cddfdaa214606c93cd98ab7ca32`.
Single Python script, +11/−5 lines. No change to Desktop/TUI versions,
Android ABI, required bundle members, archive origin, trust rules or CI.

Preparation already reads `opentui.h` to verify its FNV against the
pinned release, which also has a verified ZIP SHA-256. Use those exact
bytes as the header stream for extraction or for comparison against the
existing installation. Static library and notices are still read from
the same verified ZIP. Existing file comparison stays bounded and
requires both streams to end together. The SHA/FNV checks, atomic
first install and refusal to replace a conflicting cache are unchanged.

Official Linux x64 OpenTUI 0.9.15 ZIP: 16,801,892 bytes, SHA-256
`76a4dfc0ff2bd877e1e821a91843da6c4c5ee4d3b40adc3b626f7750d321c3b0`.
On Python 3.12.16 and 3.13.5, the first install and three warm invocations
on each side opened the header member **2→1** times (217,763 decompressed
bytes, 60,236 compressed, eliminated per call). Total ZIP member opens
were 19→18. The 18 shipped files' SHA-256 and modes matched; cache-hit
timestamps and inodes stayed stable. Four incomplete/different installed
headers and a ZIP SHA mismatch and header FNV mismatch all still refused,
without publishing or overwriting files.

Both Python versions also exercised actual Desktop `prepare_tui` from
tree `2b2411192b36b5d07f2cadb8571268b3ca26a217` through the real TUI
helper, first and warm, with the same 18 files; the warm case explicitly
sets the real x86_64 Rust host target. It does not run Cargo or launch the
terminal frontend. The checked header stays live until preparation returns
(about 213 KiB); this is an I/O/decompression count, not a claim about
application RAM, startup or whole-build latency.

Logs: `opentui-header-apply.log`, `opentui-header-python*.log`,
`opentui-header-desktop-python*.log`.
