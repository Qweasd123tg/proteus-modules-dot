# P4 / E2d61: private one-shot installed-owner exchange

Exact staged forward and reverse on Core E2d58 `734fb07354933d2e0393c3b494ac2a92f4b57498`; see `target-tree`. There is no Core CLI activation, worker registration, sandbox/namespace/grant adjustment, or change to normal streaming framing. Linux only, private `proteus-process-host/private-owner-one-shot` opt-in. The caller remains responsible for deriving and checking the installed physical executable and validating request scope before launch. A status is not an authorization.

The call uses the existing sandbox-aware owner-socket launcher. One compact request (maximum 32 KiB including its line feed), one exact fixed status from internal caller-supplied LF-terminated literals (maximum 256 bytes including delimiter), actual stdout EOF, normal successful child exit, completed request write, one deadline. The worker reads exactly one request and exits without waiting for stdin EOF; this bootstrap helper is not for streaming workers. Unsupported sandbox launches fail without a direct retry. Configured launch/phase handling in the real product has not been verified here.

The one-shot reader waits for complete raw output through EOF before it queues a frame. A normal streaming receive can stop early if it saw child exit first. This narrow helper waits for the existing frame channel, then separately checks process exit and joins the writer before testing its dispatch. It does not infer EOF from generic reader errors, parse child-controlled unknown statuses, or echo stdout on failure. Status literals and invalid requests do not widen filesystem authority.

## Verifying

From the exact patched Core tree: `cargo test --locked -p proteus-process-host --features private-owner-one-shot transport::owner_one_shot::tests -- --test-threads=1`.

Prepared cases: every byte arriving in separate input buffers; malformed/truncated/multi-line/oversized data; exact valid response followed by ordinary process exit (32 launches); correct status plus nonzero exit; valid prefix with no stdout EOF before deadline; stdout closed but child still running; configured invalid sandbox that cannot silently fall back to direct execution. These are focused test fixtures, not positive bubblewrap acceptance or a product test. The optional isolated warm-dependency `run.sh` coordinates via the stand's native build lock.

Local targeted validation on the exact staged tree: linked just `proteus-process-host` with Rust 1.95.0 and pinned existing dependency artifacts. **5/5 tests passed**, 34 unrelated tests filtered, 0.35 seconds for this test run. This was not a Cargo/Core build and did not provide a positive configured sandbox witness. See `results.log`.
