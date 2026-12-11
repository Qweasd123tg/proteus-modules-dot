# Core: borrow a profile's effective source model until a consumer needs ownership

Source: Proteus-core `f274f531d8b9a5412cfb65a19e4f67d5b0c92201`. Dot comparison pin: `a9408cd97e529ceb97dfab71908d1d468a683289`.

The settings snapshot, edit proposal, model-change comparison and JSON/TOML writers need the same answer to “what did this profile select?”. Previously the private resolver copied the alias even for a presence/equality check, and an inherited edit could ask for it twice. Now it borrows the selected text from the source metadata or current profile. The inherited-edit validator receives that selection directly, not the entire profile. An owned API field, a real edit or an output document still receives its own string. No public types, permissions, formats or validation order changed. In particular, explicit absence in source metadata is distinct from absent metadata.

* `ready.patch` SHA-256 `59b9729fa21a6727c03720afee4ab5eb9fd647a720c39ec59363a5cf4a0c1c5d`: apply to the pinned Core.
* If #0895 (shared writer keys) was applied first, use **instead** `after-0895.patch`, SHA-256 `d8e328e5c66f65dd8c17bdf54c03b324fdd022182fcf57e85f849c44c03c8084`. It is the same change, not an additional patch.

Narrow offline native Rust 1.95.0 A/B on pristine source and on #0895. The stand compiled the production resolver, proposal, change detection, both model-source writers and real preset serializers using pinned toml_edit and serde_json, with an inert AppConfig projection. The owned model-field expression was compiled, not the entire snapshot or Core binary. Each of four variants produced the same 4,632 output records: 72 source/override selections, 432 proposals (225 errors), 2,592 read-only comparisons, 1,536 paired JSON/TOML writes (576 error pairs). Compared full serialized documents, including unrelated fields and errors: 457,961-byte trace SHA-256 `8183a76bb580206405951d4f26446a917c98316a902773657206e7ad90cd578f`. Both patches passed git apply --check and reverse checks on corresponding trees.

For a synthetic read-only equality check with a 64 KiB alias in two profiles: two allocations / 131,072 requested bytes before, zero after, on both bases. Normal model names are much shorter. No claim about end-to-end latency/RAM. No full build, file save, server or UI run; no upstream write.
