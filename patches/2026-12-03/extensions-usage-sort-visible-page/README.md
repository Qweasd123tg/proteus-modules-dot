# Sort only the visible page in Usage

Extensions base: `1981a9bc21820da9ad76f32aa2215fcf3c1625fb`.
Result tree: `594b4599ad2acdb9778fb67eb6f2fc73cc8754d5`.

Apply with `git am /path/to/extensions.patch` in Extensions. A clean application reproduced the source tree; preflight also passed with #1297.

The report still computes each matching request's rank once, but selects the page before sorting its rows. The scope index breaks ties exactly as the earlier stable full sort did. Counts, filters, request numbering, page clamping and missing-metric handling remain unchanged. The default unfiltered history borrows its page directly. No API, cache or SDK protocol change.

399 exact Extensions tests passed. 15 raw native view frames matched byte for byte with built binaries, and an isolated comparison against the stock renderer matched 1,440 ranked or unranked page selections by request identity (including filtered, missing, tied, empty, negative and out-of-range cases).

On 19,500 synthetic requests and 20 measured iterations per variant, isolated ranking by newest for page 1 went from 7.77 to 6.82 ms median. The three measured ranked scenarios used 1,254,432 → 468,160 peak additional Rust heap bytes, and 2,040,768 → 468,160 total allocated bytes in the ranking step. Far-end token ranking went 17.23 → 16.28 ms; a middle cost page was mostly unchanged (35.23 → 34.51 ms). These are isolated function measurements, not whole application latency or process RAM.
