# Storage: one lowercase hex byte codec for writing and matching (#1002)

The writer and comparator now split a byte into its two lowercase hexadecimal characters in one private function. Previously both independently indexed the same alphabet. No new dependency, public type or format. Whole-input length, case-sensitive matching, early termination on a nonmatching pair, SHA-256 calculation and the two character pushes per encoded byte stay as before. The shared mapping adds 3 Rust lines and 3 source bytes overall; no application memory or speed claim.

## Apply and reverse

- Modules `22c3e08835d834ea2f7899c3148742c85d2ef693`: `d2163abaecdc406241c59907b3ef2ddb6b9492d2` → `419c7aadf8f26c7d251bab9795734a1728e4962e` → exact input.
- The same patch applies atop Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` with 93 selected Storage/context patches through #0996: `c3b318ca2a4cfcf53faf0d4b35d42f4b16e2dd1d` → `17e791a065ffd7914504404840e6426464b68afb` → exact prior stack. All 93 inputs match blob IDs at Dot `f3d7a47473f4c975677d55599eb4b0f77fe2a586`. The stack reverses to stock `ad0bb0adfe25818db4d2ce3a698869889de3d700`; do not apply that stack to current main.

A repeated application is rejected on both bases without modifying either tree. The alphabet and six public function signatures are identical. Patch SHA-256 `5d0647367f0c87f95c470302dc7a8c7cf8b59782b7d36fc407363dafce41553f`.

## Native verification

Rust 1.100.1: 25 existing native RecordStore tests per exact tree, 100 total, none ignored or filtered. Five feature metadata configurations per tree (default, sealed-only, SQLite+object, object-only, SQLite-only); both candidates built with warnings denied. The isolated lock uses 92 registry entries from the actual Modules locks; direct compilation uses matching cached dependency artifacts with workspace features including bundled libsqlite3-sys 0.39.1 and exact allocator-api2. All 15 RecordStore files per tree match Git objects before the test-only witness and after restoring the input. No full worker/Core, GUI, HTTP, or application benchmark.

A separate native witness (not shipped) checks every byte encoding against Rust's independent lowercase formatter and probes all 65,536 possible encoded pairs. Checks include wrong length, uppercase, UTF-8 and NUL; 13 buffer sizes through 1,024 bytes; wrong nibble at every position; and 169 prefix/initial-capacity combinations for appended bytes and final String capacity. Python independently derives every accepted byte pair and calculates SHA-256 for raw data and its hexadecimal projection. All four traces match byte-for-byte: SHA-256 `857d8ad523e1bf924277015c709d2fcf107ddf3e082cd7b7e3c3eace6f0c1ac2`.
