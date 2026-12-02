# Collect only the Git section addressed by a checkbox

Upstream: `Proteus-harness/Proteus-desktop-extensions`, base `c0c9bfae5991936dbab765b518285859a363159b`.

**Remove:** The click handler no longer builds every section of the Changes tree just to keep one. Both rendering and the click handler use the same membership rule in the Git change model. The handler collects only the addressed section; inactive or empty section IDs still do nothing.

**Keep:** Section order, partial files in both staging sections, conflict grouping, path order, effective checkbox logic and mutation scope. The widget, API, Core validation and permission boundaries are unchanged. No timing/RSS claim.

**Verify:** 62 native tests passed; 73 standard and 9 targeted frames matched byte-for-byte. The targeted fixture checks five unchanged POST bodies to a local mock server, with no repository mutation. Forward/reverse apply checks passed; applies alongside #1217 in either order with the same final tree. Reproduce with `python3 verify-section-checkbox.py EXTENSIONS/tests/wire.py STAGED_PACKAGES/git`.
