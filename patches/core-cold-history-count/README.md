# Core: keep a cold history count independent of complete snapshot I/O

Base: Proteus-core `58ccd1f3a261ae2a01167a0a4b6d0ac8cf2052a9`.
Apply `git am /path/to/core.patch`. A separate clean apply reproduced
tree `ce2d5523c1c4841c36dee46aad1389b97c8c8526`.

The message count already exists in cold session state. Only resident
history needs its mutex to get the current length. The resident check
is repeated after locking to account for hibernation while waiting.
The full history and conversation snapshot paths, storage bounds,
revision validation, writer ownership, and permissions do not change.

The regression pauses the real storage fixture immediately before
`ReadConversation`, after the snapshot was pinned. The old count future
waits even though the count is cached. The new count future resolves in the
same poll, for both full-read entry points. Both snapshot results equal
the original and leave the session cold and journal bytes unchanged.
No whole-app speed or memory claim.

Core library: 788 passed, 4 ignored with the existing independent storage and reference fixtures. The selected-profile patch #1309 still passes apply-check. No Portable build.
