# P6 / PR14: provider cancellation under Workflow byte pressure

Test-only patch on standalone Core tree `80e5d0abb177b6063896c3eedd9a3130dd4daddd`, resulting tree `00c31156e3030a82a39b7fc9b2d76072db0898fb`. It changes one Core test file, not broker, permissions, public APIs, or default behavior. Forward and reverse application checked against the two exact trees.

The native test runs the real Workflow host, configured synthetic Python Model/v14 worker, and actual stdio protocol. It waits for an acknowledged provider event and a blocked byte reservation. It drops the last Workflow owner without explicit close and verifies timely worker cancellation, a fresh model-catalog response and zero active/pending invocations or pending callbacks. The broker probe uses the same catalog-owned connection. A conditional assertion requires an actual recorded failure and generation advance if the worker was replaced; reuse is deliberately not required.

Observed: the worker wrote `canceled`. The broker observed an already-in-flight callback after canceling its parent, recorded a protocol failure, and started generation 2. The fresh catalog succeeded and all three counters were zero after it. A prior test incorrectly demanded PID reuse and failed twice; the representative [failed log](rejected-same-pid-assumption.log) preserves this difference. The control exercises both ordinary drain and explicit close while an independent approval is held. It does not assert PID reuse.

Native Rust 1.95.0 Core libtest: 2 focused tests passed. [Native log](native-results.log) and [ELF and dev protocol hashes](binary.json). Source files (633), cached externs and fixture identities were checked before the tests. This is not Desktop, external provider performance, or coverage of all PR14 stream families.

Run from a Core libtest ELF compiled with the existing fixture paths and exact source:
```sh
./CORE_LIBTEST --ignored --exact core::runtime::tests::execution::stream_pressure::real_v14_last_workflow_host_drop_cancels_provider_at_byte_pressure --nocapture
./CORE_LIBTEST --ignored --exact core::runtime::tests::execution::stream_pressure::real_v14_byte_pressure_then_drain_or_close_without_reading --nocapture
```

Patch SHA-256: `de422e9c7550ff83c758e6a676198c1f0d4cb837088fc19085b06333feb67962`.
