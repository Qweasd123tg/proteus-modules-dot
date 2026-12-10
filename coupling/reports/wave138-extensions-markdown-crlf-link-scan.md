# Markdown: avoid sending Windows plain-text paragraphs unrelated to URLs through the link parser

Source: Proteus-desktop-extensions `ae71d632df28529516de7e886ac72f80bac494a1`; Dot checkpoint `df7b31fe130aff5a4f48c62901f3c9872132b316`.

The plain-text renderer uses the actual Markdown autolink parser for URL boundaries, not a hand-written substitute. It already omitted unrelated paragraphs outside the first/last candidate URL on LF text. A Windows-style blank line, however, ends in LF–CR–LF rather than LF–LF. Consequently the otherwise identical CRLF input fed the *entire document* into the parser.

The fast path now also recognizes that delimiter, retains the full second line ending before the URL and includes the blank line after it. Byte offsets are translated by the existing code. When both delimiter styles occur, the established LF path takes precedence; it may keep additional nearby paragraphs but does not skip possible URLs. No normalization or change to the user's text, supported schemes, URL handling, or escaping. The renderer still reads and outputs the original full message.

**Verified**

- Rust 1.95.0, actual pinned Markdown and extension SDK, warnings denied: **67/67 baseline; 68/68 patched**. Added a native regression with 16 CRLF/mixed/unseparated boundary pairs comparing exact link ranges to full-document parsing.
- Separate instrumented builds: 2,646 combinations of Unicode, BOMs, CRLF/LF/mixed blank lines, URL candidates, punctuation, and lookalikes gave the same exact byte ranges as full-document parsing in each build. Instrumentation counted the actual bytes passed to the parser for the synthetic single-URL message: **182,320 → 50 bytes** with CRLF; existing LF counterpart unchanged at **47 → 47** (178,222 bytes of source). This is parser input, not overall I/O, memory consumption, or runtime.
- Two uninstrumented native processes received the same protocol-4 sequence, including the 182,320-byte text. All **126** full reply frames (229,130 bytes in total) were byte-identical; SHA-256 of both streams: `10d9c97b3e00ea7a5c27f023f0d88a8f72783866f3b20f15356481c28a6c503f`. Widget HTML, revision IDs, literal whitespace and link spans remained equal. No GUI, HTTP, application-wide timings or real user histories used.
- Rustfmt check and clean forward/reverse whitespace-checked patch application passed. No original repository writes.
