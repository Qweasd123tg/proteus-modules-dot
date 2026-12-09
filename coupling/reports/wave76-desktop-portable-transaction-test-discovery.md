# Wave 76 — Portable transaction tests in the existing Desktop gate

Exact bases: `Proteus-harness/Proteus-desktop@f4c129e9fefeb143a3ff568445f532fd6d0ec19b` and `Qweasd123tg/proteus-modules-dot@31b1c0e25fa3157f2ed294fa455f9dd067c3791e`. Patch `desktop-run-portable-serialization-in-release-gate.patch`: SHA-256 `af07be2a2b93b02b13045bac38f7432f6a261cc71d782d9135e1823f0c9eb8c0`, Git blob `0449325dc8dcc48ab6e0d374ef24284814a7d005`.

Desktop's only checked-in workflow, `.github/workflows/release.yml`, uses the desktop matrix argument of `scripts/release.py gates`. That gate and the offline command in `BUILDING.md` discovered only `test_release*.py`. A second execution path for the ten `test_portable_serialization.py` tests was not found in 56 exact app-owned CI/developer/script/doc files plus README. The separate Portable hook probe is not a runner for these tests. The omitted suite exercises local update serialization, the interprocess lock, failed builds/archives, base reuse, publication and preservation of earlier outputs without real builders. Its standalone command passed 10/10 while the exact old release discovery arguments selected zero tests from it.

The patch keeps the existing discovery and pin/release steps intact and explicitly runs this named module once, from `scripts/`, only in `desktop` or `all`. No broader glob, no renames, no license or executable policy change; a missing module fails (verified exit 1) rather than producing silent zero-test success. Not renaming preserves #0211's test relocation path and direct developer use. Matching offline command from a clean Desktop checkout:

```sh
(cd scripts && python3 -m unittest test_portable_serialization)
```

Evidence (Linux, Python 3.13.5):
- Exact `gates()` code, with source/build/SDK calls mocked, emitted the same discovery command plus exactly one explicit serialization run for `desktop` and `all`; neither ran for `core`, `modules`, or `extensions`.
- Replayed that real standalone Python subprocess 5 times, 10/10 each. Inclusive elapsed time 0.215–0.249 s, median **0.230 s** on this local thin fixture, not an end-to-end CI estimate. It uses temporary files, Python and a local Python lock probe only.
- Strict Git apply and reverse of the 23-file thin checkout, both on exact base and after exact #0211 + #0321. Candidate-alone thin tree `b879ac4f12b89136410e3d730c7a42ba2b445b0c`; layered tree `d507e09ccbd028036ae3290c94754da51414d4e8`. Layered serialization 10/10 (including #0211's added relative-link assertions). No full suite, Cargo, source checkout, CI, install or release was run.
