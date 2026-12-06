# E2d10: real HTTP startup, ordinary saved chat

Run **only** on a fresh, dedicated E2d6 synthetic run owned by the caller. The E2d6 producer documents its UUID before Core runs. Only its ordinary, unconverted, empty sibling is selected; the converted donor is not the target. Keep earlier evidence roots untouched.

    python3 check-ordinary-http.py \
      --fixture-root /tmp/e2d6-matched-read-NEW \
      --core-elf /path/to/ordinary/proteus --core-sha256 VERIFIED_BUILD_SHA256 \
      --reference-elf /path/to/proteus-reference-module

The Core must be an actual default-feature binary, not a libtest executable. The optional pinned local reference binary supplies the fake model binding for ordinary startup, without a send. The script checks the producer profile hash and obtains the stock worker path from it. No inherited user/profile environment, credential or model call is used. The private profiles, store and workspace come from the disposable run itself.

For JSONL and SQLite independently (or pass `--backend jsonl|sqlite`), assert:
- Exact slot + durable UUID: one loopback ready record, authenticated bootstrap returning original slot and workspace, canonical conversation returning independently known UUID and empty history, clean shutdown.
- A different UUID at the same slot: stable ID mismatch, nonzero exit before readiness.
- An absent slot with the original UUID: nonzero exit before readiness, no new numeric slot; an ordinary usable preferred session exists in both negative runs.
- Unasserted legacy startup with the existing slot: same ordinary conversation.

Emits a JSON receipt without bearer tokens or local fixture paths. Errors stop the driver rather than silently count as passes. This does not prove converted chats, multiple writes, crash recovery, Desktop, or global P4 completion.
