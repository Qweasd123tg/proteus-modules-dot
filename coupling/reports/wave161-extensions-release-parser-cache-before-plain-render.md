# Markdown → plain text: release only the departing parser cache before conversion

Target: Extensions `6f23f0b9a5869b7169700625abc564a4984efad1`; Dot inventory `9a5acb904a2235ebfe54dbb495c7bdc575e206c9`. The same shipped package advertises both text/markdown and text/plain as content formats. When one view ID changes format, the old Markdown Document cannot contribute to plain rendering. Stock removed it *after* the new HTML was built, keeping the old raw prose and parsing metadata alive across the allocation. Move that existing removal ahead of plain rendering. No modifications to Markdown/plain parsing, SDK views, fallback response, other IDs or wire format. If plain conversion fails, the old parser cache is no longer reusable; subsequent Markdown for that view is rebuilt from its source. No promise about how often a given client rebinds the same ID.

Native Rust 1.95.0, pinned package and SDK, no full Cargo build. **67/67** upstream unit tests in each version. Shipped wire exercise: 2 protocol messages each. Additional real protocol-4 fixture: **32/32 frames byte-identical** (8,063 bytes, SHA-256 `c16fc3908f2f85b346ea14479ca265144f2e81c5c21d0dd59872d9c997a31a21`). Includes plain→Markdown→plain, untouched neighboring views, references, embedded fence, literal text, empty input, autolink, Unicode and CRLF. Forward and reverse whitespace-strict apply checks passed.

An instrumented copy of each native binary counted live Rust allocation bytes in the plain conversion region, from branch entry through tree construction and eviction, before sending the frame. Inert fixture with one neighboring view, an old single prose segment of N bytes and a new plain string of 2N bytes; it presented exactly the same wire bytes. Peak **above region-entry live bytes**:

| N (old Markdown) | Stock extra peak | Patched extra peak |
|---:|---:|---:|
| 64 KiB | 131,497 B | 65,724 B |
| 256 KiB | 524,713 B | 262,332 B |
| 1 MiB | 2,097,577 B | 1,048,764 B |

The 1-MiB example started at exactly 4,226,032 live bytes in both processes and ended at 5,274,796 in both. The improvement is temporary overlap, not lasting memory reduction, and excludes other phases of replacing the view. No whole-application PSS/GUI/FPS measurement.
