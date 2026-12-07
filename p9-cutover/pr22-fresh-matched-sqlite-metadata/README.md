# P9 — matched upstream Core and storage worker: cold SQLite settings

- Core upstream `b657bfd7cbf9f11ad3853893392ffa1afe95f492`, with only the
  accompanying test applied (tree `dfb6f65a555c3af3924b79d7d2fcb7402ca71dba`).
- Modules upstream `ecb475ea49769dac060123b209f2fa4f4916dc21`, compiled offline
  with its original Cargo.lock and original SDK pin to the same upstream
  Core commit. Both original commits/trees, file bytes and mode sets were
  verified; no public branch, package release or live configuration changed.
- Worker ELF and exact fixture build identities are in `native.json`.

One real SQLite session from a completed fake-model turn is resumed with a
new process-backed storage service. A pass-through observer records the
requests for a model choice change: exactly one no-lease metadata CAS, no
AcquireWriter/Resume/Commit for that change. A second cold open reads
the saved choice and verifies the same session, journal revision, journal
hash and history. **1/1** native. The worker's upstream **1/1** JSONL test
also passed: conflicting ownership is rejected, duplicate CAS is idempotent,
and metadata-only update does not scan or modify the journal.

With this exact fresh pair the unchanged HTTP libtest group recorded **4/6**.
Two old tests insist that the first resume response is `History` even if a
tail-capable worker has only a provisional view without an immutable cursor.
The actual current pair's first frame is a decodable `Finished` (those
assertions do not expose its `ok` field). Do not claim these two passed.
A separate loopback comparison with an ordinary, **older** CLI (Core tree
`be97b2d7`) and a completed synthetic turn established why a good real chat
can take either path. Both worker versions emitted `History` then successful
`Finished` when the derived history cache was present. With the fresh worker
and only the temporary derived header withheld, it emitted
`Finished(ok=true)` without a `History` frame. Journal bytes remained
unchanged in all three runs. See `cacheless-preview.json`.

Stock Desktop at 85bfbe handles a successful `SessionOpened` with no early
History; its regular SSE session snapshot populates the view. This is
[source-visible client behavior](https://github.com/Proteus-harness/Proteus-desktop/blob/85bfbe765abe8c43f08b4ad76935e7a767fe5012/src/ui/chats.rs#L200-L239),
not a graphical launch in these checks. The next gate is to assert a
correct authoritative SSE baseline for the exact fresh worker together with
both preview modes. No whole Portable claim.

To repeat, apply the test patch to the exact Core and build the native
libtest with `cargo test --locked --jobs 1 -p proteus-core --lib --no-run`.
Bind the fresh Modules worker and reference fixture through
`PROTEUS_TEST_SESSION_STORAGE_MODULE` and `PROTEUS_TEST_REFERENCE_MODULE`.
Run `app_server::session_selection::tests::sqlite_cold_session_model_choice_does_not_acquire_a_journal_writer`.
