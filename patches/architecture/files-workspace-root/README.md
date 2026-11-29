# Files: read the addressed root from its existing listing

New Core returns the optional canonical UTF-8 workspace root on the successful root listing. Nested listing responses remain unchanged. Files uses that already-cached listing instead of fetching the session catalog for one field. A retained Core without the field uses the previous session-addressed lookup. Neither route admission nor extension protocol features change.

Apply with `git apply` in the respective checkouts:

- `core-files-root.patch`: Core `550603155239238fdf73777d53d77f327d1e7a71`
- `ext-files-root.patch`: Extensions `0377b7155cca744f9fbf8d0a32c4eae175359140`

The native Core route test covers authentication, session addressing, root metadata and its absence on a nested response. The Files wire test uses the built extension against modern and legacy fixture responses, checks that a session switch ignores stale hello metadata, and checks the absolute copy action and query count. This is not an end-to-end Desktop run or timing benchmark.
