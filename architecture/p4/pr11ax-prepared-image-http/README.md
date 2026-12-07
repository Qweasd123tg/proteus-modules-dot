# P4 / PR11ax: Cold-read a prepared conversation image through HTTP

This is a test-only bridge from the stock session-storage converter to the
existing selected Core HTTP image reader. Start from Modules AV
(`fa2b33a49583f39fe4985626d738a46bd790a266`) and Core AW
(`97f05c0d91f970efb9c70abf2602d51edd930196`) and apply the patches to their
respective trees. The previous in-memory AW fixture remains a separate control.

The producer uses synthetic conversation data and real stock storage.
The separate Core test opens the prepared artifacts using a receipt digest
passed independently by the controller. Its HTTP assertion compares the
actual returned bytes against the known fixture, not a response constructed
from bytes supplied directly to the listener by the test controller.

Prepared receipts do not activate a session. This does not test the
ordinary CLI, Desktop rendering, sending historical images to a provider, or
writing a new turn in a migrated image conversation.

## Reproduction

Build the exact two patched trees using the coordinated offline AV/AW
dependency overlays (do not reuse an unrelated executable). Modules target:
`cargo test --locked -p session-storage --lib --no-run`. Core target:
`cargo test --locked -p proteus-core --lib --features private-conversation --no-run`
with the AW test-only RecordStore dev-dependency and
`--cfg proteus_sqlite_http_fixture` on the Core libtest. Keep both artifacts'
SHA-256 pins. Run the [controller](checks/check-ax.py) in a separate scratch
directory:

```sh
python3 check-ax.py --modules-elf <path> --modules-sha256 <sha256> \
  --core-elf <path> --core-sha256 <sha256>
```

Both stock backends pass the separate producer, storage reader and Core
listener checks. Each Core reader first gets the saved image reference from
the original message in `/history`, then uses its ID for `/image`. The original
donor path is absent, all three prepared files are unchanged, and no model
or writer is called. The prior in-memory case passed as a control.
See the [native test receipt](checks/native-check.json).
