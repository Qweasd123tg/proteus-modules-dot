# Files: poll only Git paths and decoration status

The Files tree needs repository presence, paths, and status. It now uses
`GET /workspace/changes/paths`, backed by the same bounded and session-scoped
status scan as the existing detailed route. It skips diff line counts, ref
and per-file revision tokens, and HEAD details. The Git page and badge still
use their prior endpoints.

A retained Core that returns the exact unsupported-route response falls back
to the detailed query for that Files session. Other failures do not trigger
a second GET.

Apply with `git apply` in the corresponding repository:

- `core-files-git.patch`: Core `550603155239238fdf73777d53d77f327d1e7a71`
  (also applies after #1026's Core patch).
- `ext-files-git.patch`: Extensions `0377b7155cca744f9fbf8d0a32c4eae175359140`.
  Use `ext-files-git-after-1026.patch` instead if #1026's Extensions patch
  is already applied. Do not apply both variants.

The native Core tests compare the projection with detailed status inside a
nested workspace and exercise route admission. The built Files wire check
uses local simulated modern, legacy, and missing-session responses. No
Desktop latency or peak RAM measurement.
