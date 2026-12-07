# P8: Catalog renderer replacement and fallback after removal

A local Catalog package shadows the bundled renderer with the same ID.
An incompatible update leaves the installed renderer and its exact manifest
untouched. A valid update changes the advertised format while still
shadowing the bundled copy. Removing the user copy exposes the original
bundled renderer and leaves its bytes unchanged.

This is a test-only patch for the pinned Desktop revision, with no runtime
change. The one targeted native scenario compiled the real Desktop Catalog
admission, strict manifest parser/discovery and folder publication/removal
functions from 85bfbe7. Source slices and hashes are listed in extraction.json.
Unexercised paths are outside the extracted graph. The test uses already
cached DTO dependencies from a different Core pin, not a full Desktop/GPUI
build. No window, renderer subprocess, Core activation, ZIP or Portable
installation was tested.
