# Core: keep ordinary query text on a UTF-8 fast path

Source: `Proteus-harness/Proteus-core@7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Searched Dot `architecture/reduce-coupling@a5ba423d127fce4d1b944da614b84cca0db34ace`. Clean stock apply and reverse apply checked.

**Change.** The workspace/read-side lexical decoder used to push every byte to a scratch vector and revalidate the result as UTF-8 even for ordinary search text, file names, numeric pagination and provider/model IDs. When the incoming Rust string contains no `%`, it is already valid UTF-8 and only form-style `+` to space is needed. Use the standard string replacement for that case. When `%` occurs anywhere, call the original decoder unchanged; its function body was verified byte-for-byte against stock. No changes to query key parsing, which field wins an error, the required-path check, router or authorization. No claim of less heap usage overall; the public helper still returns an owned String.

**Native scope.** Compile the complete original and patched production HTTP query modules with Rust 1.95.0 and warmed Cargo.lock-pinned anyhow. Include the exact ordinary search query and Git-log parameter helpers from the pinned tree and a small presentation-only result struct for Git pagination. These are native, single-process lexical tests, not a full Cargo workspace run or HTTP round trip. No session addressing, permissions or auth probes. `rustc --test`: **3/3** including the new in-module regression, twice.

**A/B.** 39,440 direct lexical outcomes (plain ASCII, Unicode, form spaces, percent-encoded bytes including all 256 values, incomplete and malformed escapes, exact UTF-8 error byte vector, offset and error length). Another 19,200 results for ordinary search, pagination and provider/model parameters, including competing duplicate/unknown keys, encoded field names and the order of decode/parameter errors. Complete values or error chains agree in all 58,640 comparisons per run, repeated twice.

**Isolated time.** Optimized native binary; nine interleaved stock/candidate series for each case on x86_64 Linux; table shows medians in nanoseconds per call in two independently compiled runs, stock → candidate. Long cases used about 4,100 iterations per series; short cases 120,000. Tests ran on a shared machine.

| Input | Run 1 | Run 2 |
|---|---:|---:|
| 2-byte numeric | 23.6 → 18.4 | 24.1 → 18.6 |
| 11-byte plain file name | 28.2 → 20.3 | 28.7 → 20.6 |
| 1,024-byte plain ASCII | 1,167.4 → 94.7 | 1,196.0 → 98.5 |
| 1,024-byte plain Unicode | 1,716.2 → 97.5 | 1,754.0 → 105.0 |
| 1,024 bytes of `a+` | 1,384.7 → 100.1 | 1,181.8 → 99.2 |
| 1,023 bytes, initial percent escape | 1,237.3 → 1,197.0 | 1,199.3 → 1,368.9 |
| 1,023 bytes, trailing percent escape | 1,451.0 → 1,229.6 | 1,472.5 → 1,255.4 |
| 1,023 bytes dense `%2B` | 690.5 → 698.0 | 714.1 → 704.6 |
| Single `%2B` | 24.0 → 24.4 | 23.9 → 24.8 |

Large gain is specific to inputs **without percent escapes**; escaped values pay the preliminary check and still go through the original decoder. On the early-escape case the direction varied; dense and single-escape showed no benefit. Rejected alternatives specialized mixed escapes but slowed dense escapes much more. No end-to-end, GUI, FPS or PSS claim.

Reproduce: `python3 verify-query.py <Core-git-clone> ready.patch <cargo--message-format=json-artifacts> <rustc>`.

Patch SHA-256: `299256eaa672dba2fc5f45d39fb69d3acf889808f3a1e671b206a8e028e28e61`.
Witness SHA-256: `7153d1d827add00c2a04840e3ec9e60d780e3b753ad6aa3c93f838ccf64ffe20`.
