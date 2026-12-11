# W302: release the decoded Codex preparation envelope before waiting for a summary

Target: Proteus-harness/Proteus-modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`, hook/codex-context-preparation/src/lib.rs. No contracts change. Clean forward and reverse apply and changed-file rustfmt passed; independent file from W301.

The reference module runtime calls `hook.invoke(&input, ...)`. CodexPreparationHook inherits the default HookModule bridge: it serializes this typed input to a String, hands it to invoke_json, and decodes the response. This is not the same hook as CodexBaseInstructions, which overrides invoke. Previously the input frame and decoded but unused envelope fields stayed alive while doing compaction, including while waiting on a summary model. The new code still fully deserializes the original HookInput exactly once, then takes the owned event and drops the raw string before processing it. Cwd/attribution and any optional snapshot are also no longer held just because they shared the envelope. The original caller's typed input remains live for response verification. No RPC limit or feature, parse format, cancellation, compaction or retry behavior is changed. Deliberately **not** bypassing the default typed-to-JSON bridge: a naive direct typed override can accept non-UTF-8 paths or nested metadata rejected by the current round trip.

**Actual crate tests:** exact base and patched crate, 61/61 each (59 checked-in + two local probes), cached dependencies. 24 local semantic cases cover below-threshold, compaction success, inert host failure and invalid summary response, with/without optional snapshot, and three input sizes. Checked returned result, last user identity/summary, ordinary diagnostics, no calls when skipped. On both trees also checked exact errors against `serde_json::from_str::<HookInput>` for 13 malformed input variants; validly shaped metadata nested 175 levels gives the same recursion-limit error on typed and direct JSON entry. Non-UTF-8 typed cwd has the same serialization error; valid unrelated event yields Continue without a host call. No actual model, tool or credentials used.

**216 isolated allocator executions**, 3 randomly interleaved pairs per case; 2 entry routes, 2 snapshot settings, 3 input sizes, successful compaction / below-threshold / synthetic failure. Figures are requested live Rust heap above caller-owned typed state, not a PSS measurement.

| Typed fixture, large input | At entry to the summary-host callback | Highest heap during entire invoke |
|---|---:|---:|
| No snapshot (stock compact hook), 1,837,411-byte frame | 4,855,897 → 2,758,739 B | 5,386,400 → 5,386,400 B |
| Optional supplied read-only snapshot, 2,755,486-byte frame | 7,806,820 → 2,758,739 B | 8,328,244 → 8,328,244 B |

The smaller 31,075-byte no-snapshot frame saves 32,774 B at the callback. Typed and direct-JSON results agreed. Parsing already establishes the high-water mark on these fixtures: the patch reduces simultaneously retained memory *during* the summary callback, not the high-water mark of an isolated invocation. Below threshold there is no summary wait, and peak was unchanged. Default `needs_conversation() == false` for this hook; the with-snapshot rows are compatibility controls, not a claimed default. No GUI/OS totals or concurrent-agent savings measured.

Patch sha256 417902aa511d6b47f397fa25a8a1b1f339dc93d9eb460b50730181584ffd0d73. Raw receipt sha256 157ac2947ad56ded731e3e4e84bd650dd7d632d51801915d0c203171a5130f00.
