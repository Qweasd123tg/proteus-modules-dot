# Modules: release intermediate Context Pack inputs earlier

Base Modules `0debbc8c8fdaee35da3306ce23794675bbb316d5`, Core dependency
`eaece6b06e0278aaa44325cae16d487b12a140ab`.

The independent worker adapter used to keep the typed argument while the
Context Pack implementation parsed the serialized argument and gathered
context. The implementation then kept the serialized argument as well.
Now the adapter drops the intermediate typed argument after encoding and
Context Pack drops the JSON string after decoding, before any provider call.

The existing typed/JSON boundary, field order, JSON parser depth, config,
module admission and callbacks are unchanged. No pass is bypassed: this
changes lifetimes, not validation or rendered context. No runtime RAM or
latency benchmark.

Apply with `git apply --check modules.patch` then `git apply modules.patch`.
Native suite: `python scripts/test.py -p proteus-module-runtime -p context-pack`.
Build both Context Pack ZIPs with separate Cargo target dirs:
`python package.py --package context-pack --profile dev --output DIR`.
Run `timeout 25 python verify-context-workers.py OLD_WORKER NEW_WORKER`.
The verifier uses synthetic 192 KiB input and a fake provider callback;
no configured or real provider is contacted.
