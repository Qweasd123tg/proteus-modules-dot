# Portable: don't copy obsolete module workers into the replacement tree

Base: Desktop `70300f9db00670580e8d1f206ed2b4693500143a`.
Apply `desktop.patch` in the Desktop checkout. Composes with #1056.

For a Modules-only update of the installed portable covered by the update
lock, ordinary readable worker binaries owned by old module descriptors are
omitted from the staging copy. The stage still contains the old descriptors:
cleanup uses the same command validation as the copy filter and runs normally.
No module directories, files without a module descriptor or OpenCode launcher
are filtered. A separate/aliased base or an exceptional layout keeps the old
copy path. Staged-package validation, lock scope and publication are unchanged.

An instrumented two-arm fixture skipped exactly 917,504 bytes for one old worker
relative to the original copy path. Output file bytes and modes matched, and
the optional OpenCode runtime and an unrelated symlink were preserved. Other
tests cover the linked OpenCode fallback, a separate base and a failed bundle
leaving the installed portable unchanged. Baseline: 173 script tests; patch:
177. Reproduce with `python3 -m unittest discover -s scripts -p 'test_*.py'`
(Cargo is needed for the existing small fixture build). No actual portable
release or elapsed time was measured.
