# P4 / PR11au: Pair the independently sealed resume and action journal

The opt-in, externally staged import now retains the resume and original ordered-audit seals together against one verified legacy origin: canonical source locator, writer generation, both revision coordinates and journal fingerprint. The pair is prepared from one held source writer guard. The cold path verifies each existing SQLite artifact against the same origin and the independently held seals before giving the caller either result.

This is an in-process preparation and verification handle, not a persistent launch authority. A partially created pair is not eligible for use. No user profile changes, marker, public entry point, live writer, or changes to the two existing physical artifacts are introduced.

The targeted positive witness uses the stock synthetic tool lifecycle and the ordinary paged journal as its independent reference. It moves the source root out of reach and opens the paired destination. Existing resume, rich-context, attachment and ownership checks serve as controls.

See [native check receipt](checks/native-check.json).

Apply after AT Modules tree `d6988bf4c28f06a8ecf6933ad9cd7adff2cdda79`; verified result `ff77a778ef20a76d1204639763d402681c6b96c1`. Both JSONL and SQLite pass the paired cold test with all six original records and the same stored settings and operation receipt.

```sh
git apply --check /path/to/01-seal-verified-pair.patch
git apply /path/to/01-seal-verified-pair.patch
cargo test --locked -p session-storage --lib service::handoff::audit::tests::cold_audit_preserves_each_stock_tool_lifecycle_record_without_donor -- --exact
```
