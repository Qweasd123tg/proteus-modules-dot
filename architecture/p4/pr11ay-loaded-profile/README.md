# P4 / PR11ay: Observe an actually loaded profile

This is a test-only preflight for connecting a migrated chat to ordinary
launch. It does not select a store, read a user's profile, or switch the
ordinary launcher. The real resolver and loader read a synthetic include
and a two-level escaped role selection. Comparison covers physical
profile path, the full decoded role chain, effective configured input,
the already-chosen permission mode, canonical workspace, and exact
synthetic chat directory. The configured storage remains intact.

The fingerprint covers the serialized configuration plus the effective
tool boundary that serialization omits. It excludes editor-source metadata,
ambient runtime state and executable contents. The witness supplies the
resolved permission mode at the boundary; it does not test CLI flag parsing.
A fingerprint is an observation, not authorization to activate a session.

Apply [the test patch](patches/01-loaded-profile-identity.patch) on exact
Core AX tree `755e58548e6e4f527cad4af9e35357c5dc6d78d5`. Build the
Core libtest with the same coordinated AW/AX dependency overlays:
`cargo test --locked -p proteus-core --lib --features private-conversation --no-run`.
Pass the exact resulting native executable and its SHA-256 to
[the controller](checks/check-ay.py):

```sh
python3 check-ay.py --core-elf <path> --core-sha256 <sha256>
```

The controller and Rust witness run on their own synthetic fixture; no
provider, catalog, writer, ordinary CLI, or Desktop is started.

## Result

Four separate native Core test processes passed. Repeated loads agreed.
A different already-chosen permission mode changed the effective digest.
Two identical configured leaves kept distinct identities due to the full
role chain. The synthetic include, workspace and alias stayed unchanged.
See [native receipt](checks/native-check.json) and
[next cutover requirements](next-cutover.md).
