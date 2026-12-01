# Release: stream committed source trees into staging

Desktop base `1cc3cdb4008e92975c3044c3ced6992720482076`.

The release assets script owns source assembly. Previously it wrote each
`git archive` result to a temporary tar and reopened the tar to extract it
into staging. Now it extracts the same Git stream directly. Preserve
the staging tree, `data` extraction filter, Git HEAD and export attributes,
the child exit check, and final compressed archive writing. A late Git
failure does not replace a previously existing destination.

Apply with `git apply --check desktop.patch && git apply desktop.patch`.
`python -m unittest discover -s scripts -p 'test_*.py'`: 186 passed with Cargo
available. `python verify-archives.py OLD_DESKTOP NEW_DESKTOP`: 25 compared
archive members on four synthetic repositories, including symlinks, executable
records and export attributes. Normalized only creation timestamps of the
staging root and symlinks; no compressed-byte identity or full release build
is claimed. No release was published.
