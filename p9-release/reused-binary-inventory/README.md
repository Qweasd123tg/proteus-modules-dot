# P9: partial Portable binary inventory consistency

The shipped Portable helper promises to copy unselected components intact
from its **local base**. It does not authenticate that base. This is a
reproduction of a metadata consistency gap, not a failed release-signature
check and not evidence that replacing a local base file was unauthorized.

## Reproduce

Use Linux, Python 3.11 or later, and the Desktop scripts from commit
`85bfbe765abe8c43f08b4ad76935e7a767fe5012`:

```sh
python3 -I -B check.py /path/to/pinned/desktop/scripts > actual.json
cmp actual.json result.json
```

Seven source files are checked by SHA-256 before importing them; no Git
operations, network, subprocess, application binary, or build are needed.
The gate calls the exact `portable.main` (`--reuse-binaries`, and
`--components desktop --debug` once), compatibility validator, hash
inventory, filesystem staging and publication. The Desktop-only case uses
an inert installer, version and source records. Executable-marked files
are synthetic text and are never executed. Only temporary fixture
directories are written, not a real installation.

| Case | Observed with stock scripts |
|---|---|
| Consistent partial base reused | Bytes, modes and inventory preserved |
| One inert module replaced, then reused | Copy accepted; only that bin entry's recorded digest differs |
| Desktop-only partial update on the changed base | Inventory now reflects the retained module's current bytes; its old source record remains |
| Base without binary inventory reused | No inventory or digest claim added |
| Incompatible extension protocol | Structural gate rejects; previous destination and input base unchanged, no staging tree left |

The last case checks existing rollback behavior, **not** digest
enforcement. No switch of packaging defaults, release workflow/deployment
test, Portable archive or oldest-supported-runtime test is performed here.

The inventory covers files in `bin/` and the command executable named by
each packaged extension manifest. It is not a complete asset manifest.
A separately scoped check against a known ready base could report the
drifting keys for intact reuse before replacement; missing inventory
should mean **unverified**, not a bad digest. For a selected rebuild,
compare only independently verified **retained** entries. These distinctions
do not require introducing another runtime layer or changing publication.
