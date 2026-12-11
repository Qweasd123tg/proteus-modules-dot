# Desktop: admit speculative history on its typed payload before copying into display rows

Exact Desktop base 3ece093f8c7988ba462f676e0d67e3c3802539f2, Dot tip 510a3df5496ecc8bcdea71b59b39e8fd763f3942. Patch sha256 6b3d8e4a2558a80c403b133206e970aa091bf754a8606a3a05218a4dfa7014d7.

When the viewport asks for startup tail fill, Desktop requests an adjacent older page from /history/page (up to 50 rows). Previously the UI converted its messages into render rows and physically prepended them to the retained live tail, before checking whether the combined rows exceeded its 8 MiB logical cache budget; if so it immediately removed them. Converting a single long String into Arc<str> creates another allocation while the original still exists. This was not required for deciding which page fits. The new code shares one accounting function between decoded and resident rows, preserving the old inline charge, text, attachments, tools and children, order, early termination, thresholds, and existing public API. Out-of-budget rejection advances row-key sequence in one operation so the next user action still receives the same key. The already resident rows are not rebuilt or relocated. No second cost walk on success. Mandatory initial tail, explicit scroll, server, JSON wire and parser unchanged.

### Native loopback, not a full product benchmark

Pinned Desktop Api::get_with, read_history_body, History::prepend_startup_page, Transcript::prepend/Entry::from_wire and original/new charging compiled with Rust 1.95. Real local TCP, ureq 3.4.2, typed Core AppTranscriptPage, serde_json. Replaced application shell/trace and backend server with a small loopback fixture. The allocation counter runs ONLY after typed HTTP decode and around admission, therefore this neither eliminates transport/parse memory nor measures whole-app PSS. Page has coordinates from a 50,000-row history; only the requested page is transported, not 50,000 messages. Includes UTF-8 attachment metadata, tool args/results and child data.

| 50-row optional older page | Acceptance | Extra peak Rust heap before → after | Total allocated in admission before → after |
|---|---|---:|---:|
| One 16 MiB text row, other rows tiny | Reject | 16,777,232 → 0 B | 16,815,912 → 0 B |
| 50 × 192 KiB (~9.4 MiB total) | Reject | 200,092 → 0 B | 9,869,096 → 0 B |
| 50 × 8 KiB | Accept | 11,676 → 11,676 B | 448,296 → 448,296 B |
| Exactly one byte over 8 MiB combined logical charge | Reject | 8,318,888 → 0 B | 8,357,568 → 0 B |

12/12 before-after outcomes agree: ordinary, oversized single/distributed, one below/exactly at/one above boundary, old revision, stale requested cursor, wrong page range, archived view, empty, over 50 rows. Checked row-key/text-length/charge digest, count, shared next-key and cursor; below and at limit accepted on both. Added regression assertions to stock Desktop history test for allocation identity and next sibling key on rejected page. No full GUI build or claim savings for ordinary pages/the user's historical 50k trace. This is admission-level evidence; only matters if the original run actually asked for a speculative page that exceeded the budget. git apply --check --whitespace=error-all and rustfmt --check passed.

Native witness: verify.py + fixture.rs with base/ and new/ source files, prebuilt contract and transport libraries from the shared test environment; validation.txt records both arms. Production patch includes the real history regression test, not the benchmark.
