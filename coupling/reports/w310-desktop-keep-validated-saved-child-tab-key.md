# Desktop: bind a saved child to the workspace's exact document key

Base: Proteus-desktop 9b15dcc52eb2b99ae7720e26ad57788f4e3c9469. Dot review baseline e80aa11. No upstream refs changed.

When mounting a saved read-only child view, the router validates the incoming layout key, then indexes both the layout and document map under its original spelling. But the child built a *second* key by serializing the decoded target again. For a valid persisted key with different JSON whitespace, field order or escaping, the keys differ. A completed tail read could therefore be ignored as stale, and a retry timer could decide that its own mounted view was no longer visible. This is a correctness bug for noncanonical accepted keys; we do not know how frequent those keys are in existing profiles.

The patch uses the already accepted layout key for the child's private binding. A target still supplies the routing data. The same root, entity and visibility checks still gate completions and timers; equivalent but distinct layout keys are not merged. New keys still use the existing canonical serializer. This is not the earlier #1484 change to parse-once routing: git apply --check and both application orders succeeded.

Validation: verify.py compiles the pin's actual Target id/parse, binding expression, Workspace current/visible methods and native TabLayout against a headless fixture with small entity stand-ins. Stock 3/3 and candidate 3/3. Of five equivalent accepted spellings, 1/5 stock and 5/5 candidate correctly identified the current entity when active, parked or rehosted; parked/hidden/settings views remain ineligible for visibility. Close followed by reopen still rejects the old entity, and two distinct layout keys remain independent. The production GPUI retry test now opens an accepted pretty-JSON key, but the GUI suite was not built or run here.

Canonical-key incidental work, allocator-requested bytes in the isolated binding initialization only: 178-byte key 771→200 B; 2,226-byte key 11,509→2,248 B. This eliminates re-encoding, not a release of the chat, not a whole-app PSS or startup claim. No transport, authorization, persistence schema or public extension ABI changes.
