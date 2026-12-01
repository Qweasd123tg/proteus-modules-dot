# Context Pack: build queries only for configured retrieval

Modules base: `0debbc8c8fdaee35da3306ce23794675bbb316d5`.

Simple and Repo Aware used to construct some owned memory/search queries
before the helper could see there was no provider. Codex Context shares
the Repo Aware retrieval helpers. Memory now constructs its single canonical
query after checking the provider. Search admits an explicit provider and
positive result budget before constructing its query and passing the ID on.

No new policy, API, or cache. The enabled queries, order of callbacks, budgets,
provider inputs, validation, and search fallback are unchanged. Unconfigured
Simple with a normal result budget no longer clones the task text for either
discarded query. No PSS/latency benchmark.

Apply with `git apply --check modules.patch` then `git apply modules.patch`.
With #1146, both application orders give the same Git tree. Native tests:
`python scripts/test.py -p context-pack`; add `-p proteus-module-runtime`
for the stacked run. Build the two Context Pack ZIPs using separate Cargo
targets and `python package.py --package context-pack --profile dev --output DIR`,
then `timeout 25 python verify-retrieval.py OLD_WORKER NEW_WORKER`.
