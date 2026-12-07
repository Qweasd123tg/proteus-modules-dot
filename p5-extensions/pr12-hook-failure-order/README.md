# P5 / PR12: external hook failure does not reorder or fail settlement

Test-only patch uses the current public Node Hook/v8 SDK and actual Core worker processes. Two observers are deliberately named opposite their configured order. The first throws an ordinary JS error; the second returns Continue. Verify both appear once in configured order in the existing trace, the output remains unchanged and durable settlement follows that trace. The persisted result survives cold read. No postcommit observer, new permissions or ABI.

Patch SHA-256 `dc23169d2f288f33a13120281882336cf4edd1b3b83da97d5a2b96289c374164`; forward/reverse application, format and JS handshake checked. Native exact Core tree `3150a71a29cd39a7801f69f047d3d2e2c31fd53c`: `hook_runtime` **10/10** including this case. Command on the matching sources with the reference module and SessionStorage environment variables in scope and Node 24 on PATH:
```sh
cargo test --offline --locked --jobs 1 -p proteus-core --test hook_runtime -- --test-threads=1
```
This is one existing hook family / on-disk JSONL. Not a general extension admission or complete PR12 acceptance.
