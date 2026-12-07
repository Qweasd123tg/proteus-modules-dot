# E80: pair-only HTTP bounds and isolated Desktop preflight

The E78 read used `BodyWithConfig::read_to_string` without a size limit on the paired routes. This *is not* the 10 MB default of `Body::read_to_string`. [Pinned ureq API](https://docs.rs/ureq/3.4.2/ureq/struct.BodyWithConfig.html#method.read_to_string) · [Pinned limit reader](https://github.com/algesten/ureq/blob/3.4.2/src/body/limit.rs).

`paired-response-bounds.patch` applies to the exact E78 API, independently of the E79 loopback test. One private helper bounds raw stream through ureq and decoded bytes through a read fence. Allow an extra byte for EOF detection: ureq's bound alone rejects an otherwise valid response of exactly N bytes on the EOF probe. Check the bytes actually retained, before decoding JSON, so a larger response cannot be accepted as a valid truncated prefix. UTF-8 stays strict.

- Exact `/resume` and `/send` acknowledgment: **≤ 4 MiB**. An oversized `/resume` cannot create the exact-attachment ACK. An oversized send response remains **Unconfirmed; never resend**.
- Exact `/conversation`: **≤ 16 MiB**, error on excess without fallback. This is a *paired fixture boundary*, not a product history limit. E77's tiny synthetic text history is within scope; there is no assertion that an existing 50k-message history fits. Product history should continue to use its ordinary paging; the cap is not an excuse to load the entire projection in a normal chat.
- No change to stock/ordinary client, routes or dependencies. This is payload size, not a guarantee for overall PSS or deserialized allocations. Two tests target exact-cap, one-byte-over, valid prefix and invalid UTF-8. Formatted and forward/reverse checked against both E78 alone and E78 with E79. Compilation and tests **not run**.

## Smallest authentic client run (no GPUI, no real Core/product data)

Use a **separate** pinned Desk­top worktree at `abde6bcbc3b0ddb5d4cf160bb256d88ccd18db10`, E72 → E78 → E79 → E80, no local changes outside these API patches. `prepare-headless.py` checks original lock and known source blobs, then prepares a throwaway crate with the actual client constructor, proxy handling, transport, exact APIs, typed body, and E79 TEST socket responder. The host shell, unrelated API methods and two proxy/transport test modules are omitted. No app, worker, model, or GUI. Test responder is not durable Core. Source prep only; no user session data.

```sh
python3 prepare-headless.py /absolute/desktop-pilot /scratch/e80-http-probe
# Only on a stand with verified space reserve and a seeded Cargo cache:
cargo metadata --offline --format-version=1 --manifest-path /scratch/e80-http-probe/Cargo.toml >/dev/null
python3 prepare-headless.py /absolute/desktop-pilot /scratch/e80-http-probe --check-lock
cargo test --locked --offline --manifest-path /scratch/e80-http-probe/Cargo.toml selected_http_loopback -- --test-threads=1
cargo test --locked --offline --manifest-path /scratch/e80-http-probe/Cargo.toml paired_exact_body -- --test-threads=1
```

Each filter should match 2 tests. Inspect `cargo tree --locked --offline -e features -i ureq` before calling it the same feature graph: this harness deliberately activates only JSON; normal Desktop also has optional Ghostty's dependency path in the full lock. Even with the exact library versions, claim only headless client evidence.

**Why not here:** Desktop lock blob `02c7e8be2742d150937bb5085af793875871615c` pins ureq **3.4.2**, ureq-proto **0.6.4**, utf8-zero **0.8.1**; none is available as source/crate/rlib in the stand caches. The offline cache also has older bytes, http, log, serde, serde_json, uuid and anyhow than the lock. Pinning real Contracts at Core `52222101f566875c8ca102a522130fa172d3bede` is mandatory; the cached Core rlib from another revision is not a substitute. The stand has <1 MiB above the shared workspace hard floor, no reserve to resolve/build. No crates, toolchain, GUI or dependencies installed. If the isolated lock asserts a different resolution, stop and seed the exact closure rather than silently choosing cached versions. For full Desktop, stick to the locked normal checkout and toolchain instead of reusing this crate.
