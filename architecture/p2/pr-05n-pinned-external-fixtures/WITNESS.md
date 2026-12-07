# Native witness: pinned external aggregate workers

Run on Linux with Python 3.11+ and access to `/proc/<child>/exe` for owned child processes. No compiler, third-party Python packages, user data or sandbox wrappers are needed. Obtain paths and SHA-256s for the exact sealed Core CLI, Modules store ELF and separately linked Fold and Sorted SDK ELFs from the build receipt. The hashes must come from that receipt, not acceptance of whichever local binaries happen to be present. All four inputs must be native and immutable for the duration of this check.

```sh
set -eu
python3 -B witness.py --mode external \
  --host "$CLI" --host-sha256 "$CLI_SHA" \
  --store "$STORE" --store-sha256 "$STORE_SHA" \
  --fold "$FOLD" --fold-sha256 "$FOLD_SHA" \
  --sorted "$SORTED" --sorted-sha256 "$SORTED_SHA" \
  --scratch "$SYNTHETIC_WORKSPACE" --output "$OUT_JSON"
```

The script creates fresh private directories under the provided workspace; the output file must not already exist. It makes staged copies only of the approved synthetic package inputs, leaving original executables untouched. Run without parallel heavy builds if scratch space is low. No worker source or symbol shim is inserted. The test uses clean environments and each database is synthetic.

Each backend (SQLite and JSONL) uses one Core build, one storage worker, and one private root across five independent Core process launches:

1. Run a fresh event via Fold on the fixed batch `[5, -4, 10, 0]`; read its physical H1 admission and H2 accepted result.
2. Ask to run that event with Sorted. Receive the same old receipt without reading or relaunching either compute fixture.
3. Run a fresh event via Sorted on the same batch; independently verify the physical H1/H2 and distinct identities. Both algorithms return typed integers count 4, sum 11, min -4, max 10.
4. Move both fixture ELFs out of the **synthetic** install directory. Cold `show` reads the original Fold receipt.
5. Cold `show` reads the original Sorted receipt. Neither runtime loads a compute fixture or starts an extra copy of the Core host.

The test distinguishes the **installed** sibling (original file access witnessed via Linux inotify) from the **staged child** (file backing the live process via `/proc/<pid>/exe`, so executable hashes come from the actual child, not from the install path). It requires the selected child's staged digest to match the sealed build pin. The SQLite check reads a detached copy and reports mutable sidecar changes instead of masking them as bitwise equality; both accepted rows are checked for exact equality. No pre-existing journals or profiles are opened.

The fixture-gated path has no model or Workflow configured and the isolated state contains only the private ExecutionLog data, not a chat/session history. This is not a protocol compatibility, OS confinement, dynamic untrusted plugin support, hot reload, arbitrary migration, end-to-end performance or crash-recovery claim.

For a comparison with the built-in fixture path, use `--mode builtin`, omit both fixture path/hash pairs and supply the sealed 05m Core host. That control requires the extra Core executable launch for each new event. It does not count as external worker evidence.
