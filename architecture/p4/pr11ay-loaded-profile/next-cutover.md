# Next P4 cutover: preserve the saved tab's identity

Observed directly in the pinned source:
- Stock storage uses config-root/sessions/encoded-workspace/short-id; the
  stock locator verifies the workspace, short directory ID and canonical slot.
- SelectedHttpPlan currently takes a direct child of the project workspace as
  its exact transport alias. That was sufficient for the isolated AW/AX proof,
  but is generally a different string from an ordinary saved tab.
- Desktop's owned startup resumes its saved tab and requires SessionOpened
  to echo the same exact directory. Its attached mode is not an equivalent
  proof of restoring its own tab and supervising the ordinary CLI.

Do not relocate the visible tab or relax checks over arbitrary paths. Existing
path identity is a checked public identifier; it is not a new file capability.
Have the trusted offline issuer keep the verified public identity from the
stock locator alongside the canonical workspace, physical owner fence, paired
sealed artifact, and new writer identity. The selected listener should use
only that exact identifier for the chosen conversation; never open that path
from an HTTP string. Any needed internal runtime address stays internal.
This is a proposed seam, not a tested production implementation.

Acceptance: restore existing owned tab with the same config reference, read
history and its original decoded thumbnail, do one new turn, normal shutdown,
restore again, prove exactly one new turn. Repeat separately on clean layout
with owned bootstrap and make sure the existing catalog item isn't a fresh
draft. Do not conflate the second case with successful existing tab restore.

The selected request dispatcher in Core AX http.rs also has no /sessions or
/sessions/current case. Its scoped bootstrap/history success is not proof of
an existing catalog row. If Desktop requires these reads, project only the
one independently admitted existing conversation, without exposing the
ordinary storage catalog or consulting preferred/latest. Derive real count and
identity from the same committed view. Treat thumbnail and writable continuation
as distinct until a writable asset view derives from the current projection,
not the stale immutable AX seed.
