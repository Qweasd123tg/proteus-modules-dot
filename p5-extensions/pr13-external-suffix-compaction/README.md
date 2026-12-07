# P5 / PR13: opt-in external context compaction in a normal chat

Shipped Python Hook/v8 `python_suffix` with the ordinary Core coding workflow, fake model, real local JSONL storage, no permission changes or nested callbacks. Two synthetic profiles differ only by the hook subscription. After three tool-free turns, history has six messages with the hook disabled and four with the selected suffix compactor. The retained messages keep their original identities. Accepted external trace and durable checkpoint precede the normal direct model request, whose retained IDs match the checkpoint. The old journal prefix is untouched, and cold projection equals the live one.

[One exact native test](native.log) passed with both controls. [Inputs](inputs.json) identify the tested tree and real fixture binaries. Patch adds only the end-to-end test. Not a new compaction feature, does not make it default, does not demonstrate production model speed or independent sandbox storage.

```sh
cargo test --offline --locked --jobs 1 -p proteus-core --test hook_runtime -- \
  --exact opt_in_external_suffix_compaction_checkpoints_before_normal_sampling --test-threads=1
```

Bind the existing local reference model and SessionStorage fixture environment variables. The actual Python worker comes from the same Core source tree.
