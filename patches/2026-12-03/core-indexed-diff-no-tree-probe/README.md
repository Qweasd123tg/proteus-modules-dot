# Skip the HEAD tree lookup for indexed diffs

Core base: `58ccd1f3a261ae2a01167a0a4b6d0ac8cf2052a9`.
Result tree: `36ce7424178c0cc06d659062d4e9234004fe6d2e`.

Apply in Core: `git am /path/to/core.patch`. A clean application reproduced the tree. Patch preflight also passed individually on top of #1295 and #1298.

Index membership already selects comparison with HEAD when a HEAD exists. Remove the extra `ls-tree HEAD` subprocess in that case; keep it when the index has no matching path to distinguish a staged removal from a genuinely new file. No workspace boundary, pathspec, Git hardening, limits, revision pre/post checks or API changes. The existing test now covers a file removed from the index while its working copy still exists.

Four real Git subprocess fixtures in the same nested repository had byte-identical diff JSON and revision tokens before and after. Trace2 showed 8 → 7 Git invocations for each indexed file (edited or removed from the working tree). Paths absent from the index (staged deletion with a copy still on disk, untracked) stayed at 8, including the necessary tree lookup. The trace includes the hardened launcher's metadata check. 787 exact Core library tests passed, 4 ignored; includes authenticated HTTP and diff fixtures. No application timing or Portable claim.
