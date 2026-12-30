# W388: Fresh TUI HEAD, 155/155 native integration checks

Exact base `4803a720d221f10d0d9c88b2f0606684d6597782` on branch `proteus`, selected cumulative client.rs (#1147 client-only / #1191 / #1232 / #1234) blob `ca97e610f04aefe01402e33cfed5e46772fa987b`, panel.rs (#1235) `167a57820420ea0782060ae1f53421d1d6ba7214`, test-only diffs.rs #1235 fixture `7c10e3c3c169ff6ede76f63c36a08b8877c5a21c`, LaTeX layout.rs #1241 `677ee8d0ddb7a0d318558fedd35d68cd2542e4eb`. All other source at that base at the time of compilation. #1243 applied only after native run completed, it is not covered by this verification. No source branches pushed.

Rust 1.100.1 and actual pinned OpenTUI v0.9.15, official Cargo.lock, CARGO_BUILD_JOBS=1, CARGO_INCREMENTAL=0, test debug0, pinned sysroot. Command: `cargo test --offline --locked -p opencode-tui --test all --no-run`; completed in 13m55s. Exact native executable all-18bb3e768445bcff (1084 discoverable tests).

- `--exact diffs::a_plugin_image_preview_is_bounded_and_keyed --test-threads=1 --nocapture`: **1 passed, 0 failed, 0 ignored, 0.18s**, 1083 filtered.
- `plugin_limits:: plugin_surface:: plugin_claim:: plugin_behave:: --test-threads=1`: **154 passed, 0 failed, 0 ignored, 154.22s**, 930 filtered.

Total 155/155, actual integration binary, same hermetic test fixtures as W386 on earlier base. No full 1084-test claim; no user data or GPU/FPS/PSS benchmark.

Logs SHA256: build `5da7072c78877f4d4cded8b280f78487f519c9ed0abb099ece299e0eb6d5aa74`, image `8c1f50875dac578d5d43c647aae0486941f93f0c746bb4a6713de7aa37e0ce3a`, plugin suite `281c123925e46582cd1fba5137e812bc324dd73c8a27a4768c1f172007a31248`.
