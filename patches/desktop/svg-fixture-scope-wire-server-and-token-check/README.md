# Desktop: scope the SVG loopback fixture and verify redaction of the actual launch token

One test-file diff. Applies directly to Proteus-harness/Proteus-desktop 3f9c974b78762f47d0f85741f05da10495013ab0 and with all B136 residual Desktop patches. Core proc sampler comes from 339d1582ac9b197b5c83e000545daf628b0e1bef with its B136 queue. No change to the shipping program, benchmark runner, HTTP protocol, permissions, or assertions about process ownership.

Previously every WireTests test opened an extra server; five of seven did not use that outer server for its transport. The actual SSE and out-of-order/payload rejection tests still call start_wire and close their own server; the isolated package, sampler, orphan and spawned-runner cases retain their own dependencies. Temporary-directory cleanup is now registered before the optional server cleanup. The failed-launch test had searched its child process's receipt for the unrelated outer fixture token. A test-only known 48-hex-character token in the real child runner makes that check meaningful; both the argv placeholder and absence from the entire receipt are asserted.

- Python 3.12.16, real loopback SSE, renderer, spawned /bin/false and failure receipts (not a real GPU/GUI). All 11 supported test_fixture cases passed before and after. One separate test_mappings passed both. Full unmodified suites were also attempted: 11/12 before and after with the same orphan-reaper error. The host omits /proc/<pid>/task/<pid>/children; confirmed with a separate owned-child probe, normal and outside-sandbox retry. No test skips or fallbacks added to source.
- Four alternating pairs of the same 11 test_fixture cases: median wall 4.232 s → 2.442 s; ranges 4.186–4.279 / 2.406–2.476 s. Counted test-process server start/close calls 6/6 → 2/2 (child runner transport was not intercepted). These times do not establish project build speed or application FPS.
- Negative control: keep argv redacted but insert the runner's own synthetic token into an extra launch.json property. The old failed-launch test passed; the revised test fails on its actual token. No injected code in the candidate patch.
- Reproduce on conventional Linux: from examples/performance/native-svg/, python3 -m unittest -v test_fixture test_mappings with the matching sibling Proteus-core checkout. For local proof, check.py runs the 11 available cases, ab.py records pairs. Full/targeted/mutant logs and ab.json recorded separately.

Применение: git am 0001-svg-fixture-scope-wire-server-and-token-check.patch
База: 3f9c974b78762f47d0f85741f05da10495013ab0
Коммит: 716de87835b899f6d8d0341f2c0dca11453f1d25
Дерево: 270b672342b1b40ef327bf492ea73cfab8ee0c6b
Компонент комплекта: desktop
