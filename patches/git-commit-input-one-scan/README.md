# Project Git counts and the commit suggestion together

Upstream: `Proteus-harness/Proteus-desktop-extensions`, base `c0c9bfae5991936dbab765b518285859a363159b`.

**Remove:** Independent scans to choose the single file for the default commit message after counting changes, and the second calculation of that same message for the editor placeholder. The Git extension's change model now returns counts and the optional candidate in one pass. The editor uses one formatted suggestion for both availability and placeholder; submitting typed text does not format a suggestion.

**Keep:** All existing selection, conflict, whitespace and explicit-message rules; the panel and submission consume the same model. Selecting a suggestion and deciding whether submission is blocked remain distinct (all conflicts suppress the suggestion; unstaged conflicts block submission). Rendering grouped file rows is separate. No change to Core validation, permissions, commit/preview operation, API, protocol, or hooks. No timing claim.

**Verify:** 62 native tests passed (`cargo test --locked -p extension-git`). 73 standard and 14 targeted frames matched byte-for-byte. Seven targeted scenarios include implicit and explicit input, single tracked/staged entries, multiple candidates, whitespace, and conflict states; three HTTP POST bodies matched against a dummy local server, with no real commit. Both patch directions checked. To emit targeted frames: `python3 verify-commit-input.py EXTENSIONS/tests/wire.py STAGED_PACKAGES/git`.
