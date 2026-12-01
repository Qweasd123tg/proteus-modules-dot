# File Tools: borrow validated paths in read_many_files

Modules base `0debbc8c8fdaee35da3306ce23794675bbb316d5`.

The parsed call owns each path. Collect borrowed strings during argument
validation rather than duplicating those paths before the file loop.
All element types are still checked up front. The limit check, workspace
validation, UTF-8 boundaries, path order and returned metadata are unchanged.

Apply with `git apply --check modules.patch` then `git apply modules.patch`.
Native suite: `python scripts/test.py -p file-tools` (34 tests).
Package both workers with `python package.py --profile dev --package file-tools --output DIR`,
then run `timeout 25 python verify-read-many.py OLD_WORKER NEW_WORKER`.
SHA-distinct binaries produced seven byte-identical frames. The read-only
fixtures include Unicode and numbered paths, a shared byte budget, 20 items,
and three invalid argument cases. No speed or RSS measurement.
