# ARCH160 · Core examples: one wire ID grammar

Core `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, Dot `90d4f0b2d7319af3f0878415eea6120bade088d6`. Candidate on the existing Python Component v1 transport; originals and remotes untouched.

Initialize and ordinary frames duplicated the same direction and decimal field parsing. Give both one private field parser, then use the parsed generation/sequence values under each caller's existing policy: exact zero at initialize, ordinary generation matching and existing zero allowance for caller-specific operations. Preserve the caller-specific diagnostics and the left-to-right error order. One file, **+23/−17**, six structural lines added to remove a separate grammar owner and redundant reparsing; not a source-size reduction. No changes to who can call tools, scope, lineage, callback dispatch, schema, or Rust Core.

## Native and grammar checks

- Four variants: clean stock/candidate, then exact production-source slices of the series through #0741 stock/candidate. `probe.py` checks **40,144** direct parser cases per variant using an independent grammar oracle, including 53 successes and 40,091 expected refusals. Includes ordinary malformed inputs, direction/sequence/generation order, valid ASCII, non-ASCII legacy conversion diagnostics and Python's integer digit boundary. Exact case-response SHA-256: `185874c379c0aec87c8b88c6df9e08a8b349b3e4db0dd6494bbad689ee5cea04`.
- The same probe runs the actual tgrep example over Component v1 stdio for **42 subprocesses per variant**: 4 accepted/18 refused initialize cases and 3 accepted/17 refused ordinary frames. Requests, replies, exit codes and final diagnostic type/text match. Traceback paths/line numbers are not compared. SHA-256 `669566322eb2bd41fe8ac5b2caed4e35eb3bb33597a684acf2c018ff921195c4`. A deliberate reordering of the two syntax checks fails the oracle.
- The stock tgrep suite passes 4 tests per variant; 4 indexed tests per variant remain skipped since no tgrep binary is installed. The existing ARCH159 native example host probe also passes **136 Workflow scenarios, 3,193 host callbacks per variant** (in-memory model/tools, real Python worker, already verified result UUIDs normalized by first-use). SHA-256 `45273542e6568ca4b750d54508c7f257d43bb9f0f5e985475ccf8f3a72a35d3d`. This covers the reverse-direction replies in normal operation.
- On 512 successful initializes plus 512 successful ordinary frames, a test-only monitor of Python `int(…)` records **4,096 → 2,048** conversions (once, not twice per field). This is an operation count, not a product timing/RAM claim.

The native fixture never uses external services or invokes a real tool. No full Rust or portable build, live model, production storage, GUI or native tgrep index/daemon was tested.

```sh
for variant in stock chosen stack-stock stack-chosen; do
    python3 -B probe.py "$variant"
    python3 -B "$variant/examples/modules/tgrep-search/tests.py"
done
```

## Git proof

`verify.py` and `trees.log`: 17 exact forward/reverse pairs, candidate-before/after order equality, zero whitespace errors, exactly one touched file. Mode/blob receipt checks identify the exact tested transport/tgrep bytes; `workflow-source-proof.log` separately checks the agent-worker and checkpoint bytes in stock and full trees. Core stack #0631 excluded, #0693 uses the resident #0682-compatible companion; optional H/B/O remain optional and distinct.

| Variant | Before tree | With patch |
|---|---|---|
| Clean Core | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `a9e0f34a718fddaece6cd889551cf1ebaf515f30` |
| 55 compatible changes through #0741 | `6f9c762d4460d1821c93bcfcda9dd4b2d2c5536c` | `52b2abbc73db620d926e2a80cc216036faf0d041` |
| With optional H/B | `7181053c8d4020a6581d473700d80cb91e152602` | `6f7b6c5eaf8d47494b85505872e338c2527a03be` |
| With optional H/B/O | `a9c4dc56a247bcff579c1ae664cb0c163cdb13ec` | `7cc06083ac387006175ec10c797dcd2d88b49298` |
