# Core B58: reuse the freshly published history counts in /context

Exact Core base `5f47abc619b0086c0a09ab52d82eb2e65f59977a`. `candidate.patch` strictly applies in both orders with #1458, B36, B38, and the proposed #1507 replacement (see `coapply.log`, in that order).

Cold `/context` used the common validated conversation rebuild when the compact saved history summary was missing. After it built and saved the full display read model, the header already contained the exact derived counts. The caller discarded that value and walked the same canonical rows again, including JSON byte counting for nested tool arguments and metadata. Return the exact small counts only if the original cache publication succeeds. The existing warm typed conversation validation still runs when selected, and any absent/failed cache continues to fall back to counts from the same owned conversation. No new cache read, stale-summary shortcut, wire field, extra dependency, or change to how the cache is validated/published. A late HEAD write failure yields the same result and still does the same two counts as before; the avoided pass applies only after complete successful publication.

`run.sh` compiles the unchanged history statistic and JSON counting implementations and exact before/after summary/publication functions with warm Cargo-selected serde/Contracts. A deterministic in-process storage boundary records operation order, header representation and errors; does not start HTTP, read the journal, open a real cache, or execute tools. For 128 messages, six branches returned identical summary bytes, fixture header bytes where written, trace and error:

| Branch | Canonical row visits before → after |
|---|---:|
| Cold, both cache writes succeed | 256 → 128 |
| Warm typed conversation | 128 → 128 |
| Cache rejects model identity | 128 → 128 |
| Earlier cache section write fails | 128 → 128 |
| Final HEAD write fails | 256 → 256 |
| Source validation errors | 0 → 0 |

Synthetic metadata-heavy input stored about 2 MiB of escaped string payload across the 128 already owned canonical rows. Median timed stages: **8.58 → 4.68 ms** with 21 pairs and alternating order; the broader data setup, live storage writes, end-to-end app latency and PSS were excluded. The probe binary was 2.35 MB and removed. No full suite or Portable run, and no publishing.

**Caller audit (source-only).** The two `save_model_sections` callers forward its optional return unchanged. Startup's two `StartupProjection::save` callers use `.is_some()` or discard the result. The incremental caller of `save_model` tests `.is_some()`; the test-only direct save helper discards the result. The existing startup-save differential test compares owned/borrowed results and tests `.is_none()`, so both now carry the same typed counts on success. No caller matched `Some(())`, and the lower-level `publish` still has the old unit-return signature. No separate `save_owned_model` exists at this pin.

The remote SessionStore alias, view submodule and project method are unconditional. `current_context_summary` and its reused conversation read are unconditional like the old fallback; only the preexisting compact-summary lookup in stored_snapshot remains guarded by Unix cfg. Windows was inspected in source, not built. The native proof is an exact extract, not a full Core typecheck.

Применение: git am 0001-core-reuse-published-context-history-summary.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 9fc994040b3d2bf2689013c9b80035e345ff434b
Дерево: e7bcf9ddfd80f76f501f626b897fcf1cc4987a8d
