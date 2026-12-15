# ARCH191 Build — archive needs the already validated version (#0933)

**READY for exact source application and scoped checks.** Production has one caller of the private `portable.archive` helper. It already passes the published workspace and the version from the validated stage, while holding the update lock. The fallback that chose the default `PORTABLE` directory and parsed the package record again was used only by six direct test invocations. Remove that second owner of bundle/name selection. The helper now requires both inputs. CLI flags, filename grammar, stage verification, source pins, receipts, destination locks, atomic replacement, file permissions, archive format and predecessor operations are unchanged.

* Build script: **+1/−4** (−3 lines). Tests: **+6/−6**, with exact fixture version supplied explicitly. No assertions removed and no app/Rust source change.
* This does not claim a startup or memory win. Production already supplied the version and did not take the fallback. It now cannot accidentally select a default bundle or reopen provenance for naming just because a caller omitted an argument.
* Writing the tar still reads/bundles the manifest bytes. The eliminated path is a separate manifest **parse for choosing the archive filename**, not the required packaging I/O. A failure during archive writing still preserves any previous archive even though the validated package directory has already been published, as before. No stronger bundle-plus-archive transaction is claimed.

## Exact sources and patches

Fresh Desktop `60b0612f74337388fe4d42dd172a5083cd7d6db6`; pristine `8814d334d39484e34da734d324d1e34ff415cc53`. Dot `1ca2a75b7f61c867be0c197d6b3d89e74da2323f` through #0927; **all 113 Desktop predecessors** from the canonical ledger. Core `438d692256c7ba7816752ce707d71127a6ceed73` is unmodified and not built.

| Input | Patch / SHA-256 | Before tree | After tree |
|---|---|---|---|
| Latest Desktop | `build-archive-require-validated-version.patch` / `4f06d4957087601760ae1099d482d0e43a9cacdeb9f1f3edd0c220ed10572d8d` | `533ca65d278b52f9e08f4aeec408af3a7e9cf884` | `95b4468b9896db408a291e1f63993a82571e6459` |
| Canonical archive through #0927 | Same primary patch, no extra context adaptation | `d9d5171e047472f9ac4ff37c8155954e3ffed357` | `a72111333bd659262beb2dbcb4ecc700c902a086` |
| Pristine Desktop | `build-archive-require-validated-version-old-stock.patch` / `b1c0c5db4ad852076e3bd9263a279193d9a6ef8d401a752d52966ebe0d2d3fcb` | `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64` | `2e9c16200adbfa24e009970585bde16161b4777d` |

Select one variant. Pristine has different blob headers and surrounding code, but the same behavioral change. Strict whitespace and cached forward/reverse, no three-way, duplicate application rejected. Reversing the candidate and all 113 actually selected predecessors restored the original pristine tree.

## Evidence

* Real local Python filesystem transaction via `portable.main`: candidate and stock agree in 22 cases per A/B pair. Includes reused normal, explicit and symlinked base; Core/Desktop/Extensions/multiple partial modes; Forge and normal output; full/pinned and plan/no-archive modes; wrong/dirty TUI pin, failed stage assembly, invalid saved version, restore-blocking previous directory and archive-writer failure. Builders produce synthetic files; external subprocess commands are forbidden in this witness.
* Per 22 cases: 18 real staged manifest reads, 13 real base manifest reads, **no read for naming after publication**. Real `flock`, directory publication, file conversion into gzip/tar, previous archive byte/mode preservation and temporary cleanup are exercised. There were 15 committed package directories, 12 valid new archives (SHA and manifest bytes exact), 6 expected failures overall. The writer-failure case preserves its previous archive and matches the pre-existing post-publication state. No partially staged directory or temporary archive leaked.
* Native Python suites: existing assertions around overlapping updates, cleanup, failure during add/compress/close/replace, hardlinks, staged compatibility, pinned-revision refusal and Core/Modules hook packaging. Fresh includes one pre-existing tracked-source regression test about a linked hook fixture absent from both archived inputs, not filtered or removed by the candidate.
* Negative controls detect post-publish provenance parse, reusing stale base for name, and accidentally allowing an absent version. A separate signature check requires both bundle and keyword version and passes on each interpreter.

No actual build/compiler, complete Portable, true binary provenance, real release publication, sandbox change or remotes. The full and pinned cases are source-selection and validation fixtures, not an assertion that the product was built from a selected commit; accepting an actual build still requires checking staged records and running binary provenance against explicit clean sources. The completed logs and exact witness checksums are in `attestation.json`.
