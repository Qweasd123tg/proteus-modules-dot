# Storage: one order for owned SQLite attempt identities (#0960)

The ordered triple `opened_id → execution_id → terminal_operation_id` was listed separately for reserving SQL columns, testing a selected owner for absence, and framing an owned-record digest. All three now use one private `owner_ids` projection. Validation still uses the same explicit non-nil and pairwise-distinct guard. SQL statements and their evaluation order, the three uniqueness/foreign-identity checks, hashing domains and byte order, terminal authentication, read and write transactions, lease limits and fsync/commit/recovery order do not change. No new public ABI, persistence format, allocations, migrations or checks. Rust product code +11/−16 (net −5); no shipped tests changed. No speed/RAM claim.

## Apply and reverse

Use `current.patch` once on either:

- Modules `279b7fb56d14b7d45b2bfd67226271cda78b0a64`: tree `7c7957e845629ae429a35647bf18ef8f572802d7` → `5677109b094a7e843741b80882ac1b716e380a1e` → exact original tree.
- The historical Storage chain from Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`, original tree `ad0bb0adfe25818db4d2ce3a698869889de3d700`, after its 87 prior selected ready/required context patches through #0954 (Dot `a9a9084c6ce7f9e2849f3867d4b8834ece356fe6`). Archive tree `f45dbf0ab7fe6c9130d5ab237e1adfcafd6ef2ea` → `4c1745cb6176b974d6474d9f722569dd74e770a0` → exact previous stacked tree. The old chain also reverses to original stock. Prior optional variants are excluded; do not reapply the old chain to latest.

Git-index proof rejected second application without changing either target. Each of the 15 RecordStore files was compared against its exact tree blob in each isolated source set before running, and after the temporary test overlay was restored. Patch SHA-256 `b0267d5e1cf5ed4055313c31582667d1a47ea21de004fd332cc2c1e189da2195`.

## Native verification

Rust 1.100.1 built each of the four isolated exact RecordStore sources with the four declared features and separately emitted metadata without features. Eight existing tests passed per variant (32 total), including exact retry, restart/cold ownership, pending vs absence, generation and quiescent fences, and canonical revision/reopen. No source/package substitution: the reduced lock retains 92 exact registry entries from each real outer lock. Native provenance in direct logs records version/checksum, dependency paths, used features, archive SHAs and the matching bundled SQLite 0.39.1 native library. Registry artifacts include a feature superset matching their warm workspace compilation rather than claiming a minimal Cargo feature build. The actual current Modules lock pins Core `83040d80a2ed41ba2eca5ea80f5acbc2e08fc9d5`, not current Core main. No alternate Core binary, downloads or full Modules/Core/CLI/HTTP/GPUI claim.

A separately compiled test-only overlay re-exercised the exact product source using eight ordinary deterministic SQLite sessions per variant. It checked cold/lease status, explicit absence, retry and normal terminal completion. The oracle verified the three bound SQL IDs, eight raw opening BLOBs, eight raw fact BLOBs and matching receipt digests independently with Python hashlib; all 72 unrelated selected-owner refusals per variant matched. Raw persisted and refusal records were byte-for-byte the same across all four traces, SHA-256 `df960e3d2f721c95d94f088fffe058c2d205c7ae7007bf9aaeb8ac16ef6cd420`. No overlay shipped or left in original test sources. This validates RecordStore SQLite with live local databases, not a packaged worker or end-to-end runtime.
