# Wave 79 — Desktop release patch integration checkpoint

Exact upstream `Proteus-harness/Proteus-desktop@f4c129e9fefeb143a3ff568445f532fd6d0ec19b`; official patch snapshot `Qweasd123tg/proteus-modules-dot@d3be67567a364e724cbe8f6006d6f7cb225830f3`. All 25 fixture-source paths were checked against the upstream Git blobs and modes, and all raw patch files against the Dot blob SHA and size. This is an isolated thin checkout, not the entire Desktop repository.

**Main receipt:** #0319 → #0320 corrected → #0321 → #0322 → #0323 → #0324 all passed strict `git apply --check --index --whitespace=error` and actual apply, no stderr. Exact thin tree `4534154b506e77a478d755f39cfc06f5bed20540` → `fdfc4ba878e46055700a0d06db73ccbad2214d9f`. Strict descending reverse returned every intermediate tree and the original modes/bytes; no untracked files or worktree diff remained. #0320 was the corrected Git blob `e3f3d9fb8839fbf54cc5c1458543b814aada746b`, and patched `scripts/test.py` was executable (mode `100755`, blob `6350f1609c8eb6777e4d928db83cfa7731725305`).

**Stock Python, one combined invocation, 117/117:**

| Suite | Passed |
|---|---:|
| `test_release` (whole file) | 29 |
| `test_portable_serialization` | 10 |
| `test_release_source_record` | 3 |
| `test_release_tracked_sources` | 3 |
| `test_release_cargo_binary` | 44 |
| `test_release_runner_selection` | 28 |

Linux, CPython 3.13.5 and Git 2.47.3; synthetic local Git, files and the stock trivial C/ELF fixture. Cargo-facing commands were mocked. No network for testing; without Cargo, a real provider/SDK invocation, CI, installation, native Desktop or Portable assembly.

**Separate neighbor receipt:** alternate index alone, #0147 → #0211 → the six main patches, ending tree `d7e7d4e6fed3a23d883081965a6bbff41fe7dd09`. Strict forward and reverse passed, original index unchanged. The 117 tests were not rerun with these optional neighbors.

## Measured wall and disk

- Exact local checkout preparation 0.080 s. Main strict forward 0.057 s; combined Python process 1.737 s wall (unittest body 1.529 s); main exact reverse 0.043 s. Separate neighbor check plus reverse 0.086 s.
- Whole verification wall was 1.980 s including measurements and neighbor check, plus the 0.080 s preparation. This excludes fetching refs and writing the harness/report; it is not a native build estimate.

| Scratch checkpoint | Logical bytes | Allocated bytes |
|---|---:|---:|
| Before forward | 348,216 | 524,288 |
| Before Python | 430,925 | 675,840 |
| After Python | 461,496 | 708,608 |
| After main reverse | 451,684 | 700,416 |
| After separate neighbor check | 506,088 | 827,392 |

GNU `du -s -B1 --apparent-size` vs `du -s -B1` on the whole scratch folder including raw patches, harness, logs, Git objects and indexes, but before writing the resulting receipt/report. These are checkpoint sizes, not transient disk or RAM peaks. The temporary test directory was empty after the run. The main six raw patches sum to 22,611 bytes. Git objects produced in the index checks remain inside this disposable fixture.

Machine receipt `aggregate-receipt.json` SHA-256 `20c95c6e138a5df2c9a45b87da69beb7881d7b063a21b4dea4032b61f4678ae6`; combined test log SHA-256 `fa6400bd23ddd27c4a6a7209faff21bb4ebf89b05c3ebc0e43cefdadc727d322`. No additional patch or publication.
