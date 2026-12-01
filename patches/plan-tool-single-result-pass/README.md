# Plan Tool: count statuses in the result construction pass

Modules base `0debbc8c8fdaee35da3306ce23794675bbb316d5`.

The plan tool owns both its status counters and result rows. After argument
validation, count each step as it moves into its result row instead of making
a separate full pass through the steps. Preserve validation, counters, rows,
JSON field order and missing/invalid input behavior. No state or SDK changes.

Apply with `git apply --check modules.patch && git apply modules.patch`.
`python scripts/test.py -p plan-tool`: seven native tests.
Build both workers with `cargo build --locked -p proteus-plan-tool-module
--bin proteus-plan-tool-module`, then run `timeout 20 python
verify-plan-tool.py OLD_WORKER NEW_WORKER`. SHA-distinct native executables
matched six complete raw frames across five inert cases, including 3,001
mixed Unicode steps, empty input and invalid arguments. No runtime benchmark.
