# P4 / E2d66: explicit packaged read-only acceptance

The controller first uses the digest-pinned E2d65 fixture pair to prepare
and close a confirmed V3 chat on each disposable SQLite and JSONL donor. It
keeps the same custody and saved chats, but replaces the copied fixture
release with the exact nonfixture Core and storage worker. No fixture
environment variable, runtime pin, or executable selector is passed to the
reader. The driver checks the Core manufacturing receipt against the
supplied build-time worker pin and descriptor; the actual startup still
uses only the pins embedded in Core.

Run in the serialized native lane; the controller does not do builds,
stand-wide reclamation, installs outside its private `/tmp` subtree, or
schedule itself. Read receipts and optional archives come from the exact
native build. The old seed artifacts come from `pr11e2e65-build`.

```sh
python3 -IB recovery/pr11e2e66-native/read-confirmed-only.py \
  --disposable-native-pinned-read \
  --core-tree "$CORE_TREE" --core-receipt "$CORE_RECEIPT" --core-archive "$CORE_ARCHIVE" \
  --worker-tree "$MODULES_TREE" --worker-receipt "$MODULES_RECEIPT" --worker-archive "$MODULES_ARCHIVE" \
  --worker-pin "$APPROVED_WORKER_PIN" --descriptor "$APPROVED_DESCRIPTOR"
```

- Require an authenticated HTTP listener for the exact saved alias and
  full UUID. `/bootstrap`, `/conversation`, `/resume` and the sole catalog
  row must agree with the independent six-message oracle.
- Refuse both send routes; check that the same listener remains healthy
  on `/bootstrap` and returns the same transcript and idle activity.
  The selected router has no dedicated `/health` endpoint.
- Refuse startup with the wrong UUID, with the bundled executable absent,
  and with a one-byte change of the copied worker's ELF magic that leaves
  its size unchanged. The last case requires the exact fingerprint
  refusal before HTTP readiness; the altered file is never directly
  executed. Restore the original byte/digest and verify both cold opens
  again.
- Compare the donor journal, profile and session metadata, selected
  custody inventory, Control record and receiver application rows after
  read/refusal. A diagnostic lock or SQLite sidecar can legitimately
  change; the test does not claim the filesystem was untouched.

This is a release-shaped, nonfixture read of synthetic sessions with an
approved test descriptor. It is not a successful deployment from the
product installer or a positive run in the configured shipping sandbox.
The observation does not certify the desktop, automatic migrated routing,
or write authority.
