# Desktop: one shutdown owner for the preferences writer

**ARCH189 / proposed #0917.** The writer previously stored the worker's shared state directly and implemented the closing flag/wake itself on drop, while its separate shutdown handle implemented exactly the same transition. It now stores the existing handle and uses its `begin` on drop. **One product file, +8/−9 lines and −42 UTF-8 bytes.** There is no new reference-counted allocation or clone on drop. The explicit handle API, current/pending snapshot policy, disk-worker ownership and completion revisions, first close flag before wake, and flush behavior are unchanged. This does not change what is persisted, the layout, accepted/draft state, or the preferences format.

## Exact application / rollback

- Latest Desktop `60b0612f74337388fe4d42dd172a5083cd7d6db6`: `533ca65d278b52f9e08f4aeec408af3a7e9cf884 → 45534ee46e1159e9e2002ebe3877823fce6d94a1`.
- Clean historical `8814d334d39484e34da734d324d1e34ff415cc53`: `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 → e745335c90b8d8431a87bb7bc2041d7a3edd88f6`.
- Dot `53fd38a9a7767714f48fa57036d49dde21b3f0e3` through #0915, 109 exact Desktop entries applied/reversed: `faf02c58ab7a2c48f1c5013bbe1da6d10bd66b54 → b480744d8c3825c0d79e15656b7b5a1af8667de8`.
- Strict forward/reverse on all three restores exact prior trees. Optional R18 commutes (`9e9259e0fcdc5f4e7245b272a44cba157a2fc80c` both). No remote writes.
- Patch SHA-256 `6a9893ed53fe9b8b1f8b7a6f20118f62f90388debf7236e8b82e5e165daf37cb`.

## Native targeted A/B

**48 native Rust tests passed** (six unchanged writer tests and two added writer tests on each of six exact before/after source trees). The actual production writer module uses real native threads, mutex/condvar, and exact Cargo.lock dependencies including real `async-channel` 2.5.0. The 40-case blocking/writing/failing-file-callback matrix per tree has identical ordered outcomes SHA-256 `f92ad4017debb4b088e9c2671143fba75c83ce1c09981eccd198285320ef52cc`: direct shutdown, retained handle, repeat begin, drop-only, pending replacement, close while busy and one bounded wake. Drop-only is also tested in 64 idle closures per tree. Four compiling mutations detected by native assertions. No sleeps to drive matrix sequencing; timing is not part of the digest. Rustfmt check passed.

The file callback writes a synthetic value in an isolated temporary directory. The seventh original test (full Preferences struct/serializer), GPUI quit integration and full Desktop were not run. `bash run.sh SOURCE [SOURCE...]` builds only the offline writer fixture against Desktop's locked registry versions. Use `PROTEUS_RUST_ENV` to select the warmed Rust/Cargo cache. For optional disposable native negative cases, set `PROTEUS_WRITER_TEST_TMP` for run.sh and pass that completed fixture directory to `bash mutate.sh`. No user preferences, original checkouts or runtime processes were touched.
