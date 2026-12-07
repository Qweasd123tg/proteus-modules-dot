# P8 / PR17: one response path for model settings

Move the response projection for model name, reasoning effort and reasoning enabled into existing application handlers. HTTP and stdio retain their own session addressing, send/cancel scheduling and response envelopes. The same existing owner does admission, persistence and mutation. No new request, permission, profile field or protocol version. The special idle-stdio model-configuration command is unchanged. The patch removes eleven net lines across three files.

Exact Core base `56ef5cb60e92dbdf99ec3f132e2fb2126d5833e1` → `4558aa107cc9c4ab4acae5c0cfcd3d2354267bc1`. Applied and reversed against the exact trees; candidate CLI built with `cargo build --offline --locked --jobs 1 -p proteus-core --bin proteus`. See [tree and binary hashes](inputs.json).

[Verification](native.log): four runs (old/new Core × real stdio/HTTP on localhost), each on an independent synthetic profile with native fake model and real JSONL storage processes. Compared eight normalized replies end to end, including original whitespace in the model response, effective trim, all reasoning settings, a rejected blank name, and a cold read after shutdown. No history mutation; one test journal per run, unchanged bytes. Normalization replaces only isolated directory paths. No Desktop/GUI or network provider.

Run against the source checkout and the two exact binaries plus known fixture executables:
```sh
python3 -IB verify-setting-responses.py CORE_SOURCE OLD_CLI NEW_CLI REFERENCE_MODULE STORAGE_MODULE
```
