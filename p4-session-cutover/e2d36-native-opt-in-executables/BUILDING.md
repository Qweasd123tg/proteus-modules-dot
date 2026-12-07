# E2d36: isolated P4 executable pair

`build_pair.py` builds two ordinary Linux executable targets with **explicit experimental features**. It is not a system installer, Portable pack, runtime controller, or release build. It does not launch either executable or change the normal Cargo, installer, or packaging defaults.

| Executable | Requested features | Relevant resolved features |
|---|---|---|
| `bin/proteus` from the Core workspace | `private-conversation` | protocol conversation + owner-resolution |
| `bin/proteus-session-storage-module` from Modules | `private-conversation,private-owner-resolution` | also `private-record-store`; same Core's protocol conversation + owner-resolution |

Use Python 3.11+, a trusted local Linux toolchain and offline Cargo homes. Provide both checkout roots, both exact staged tree IDs, and the SHA-256 of the effective Modules lockfile. In a **separate scratch Modules checkout**, redirect the six Core workspace dependency entries to the matching Core checkout and regenerate that scratch lockfile before calling the recipe. The recipe checks that the overlay changes only those dependency sources, not flags or unrelated manifest values. It does not create or modify the overlay. Package sources and manifests must be stable while it runs.

A new output directory and separate Cargo build targets are used by default. For a constrained stand, give the two existing trusted Cargo targets and the shared native lock explicitly. Cargo may reuse matching dependencies, but a cache-hit top-level executable is refused in warm-target mode. Package.py and its feature-insensitive artifact-reuse index are not used. A partially failed output can contain logs or binaries; it is not a complete pair unless `build-provenance.json` exists and the binary hashes match. Build logs record exact Cargo target metadata; build provenance pins tool hashes, source trees, effective manifests/locks, expected features, and copied executable hashes.

Example, after preparing the scratch checkouts and environment variables:

```sh
python3 build_pair.py \
  --core "$CORE" --core-tree "$CORE_TREE" --core-cargo-home "$CORE_CARGO_HOME" \
  --modules "$MODULES" --modules-tree "$MODULES_TREE" --modules-lock-sha256 "$MODULES_LOCK_SHA" \
  --modules-cargo-home "$MODULES_CARGO_HOME" --toolchain "$TOOLCHAIN" \
  --output "$NEW_OUTPUT" --plan
```

Remove `--plan` to build; `--plan` validates inputs and prints the commands without invoking Cargo. Use `--core-debug0` only when deliberately matching a Core dev cache. Even a verified executable pair does **not** establish production controller admission, selection after restart, ordinary-chat cutover, or GUI behavior; those need separate tests.
