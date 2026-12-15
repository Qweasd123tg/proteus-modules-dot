# ARCH175 Core: do not clone runtime events ACP will ignore

Pass the shared runtime event from the prompt loop directly to its
projection. Check the borrowed envelope's session and selected root thread
before `Arc::unwrap_or_clone`. `TurnStarted` still latches the first root for
the same session, but is not itself emitted and no longer needs a payload
copy. Rejected envelopes are dropped without a clone. Admitted uniquely
owned events still move their payload, and admitted shared events still
clone once where the existing owned projection needs them.

The emitted update construction, overlap validation, tool-result/plan
order, and error conversion are untouched. The prompt's subscription,
first-event/terminal order, cancellation, session identity requirements,
approval and input handling are unchanged. Two files, +24/-10 including
the test helper's call-site adaptation. No new wire fields or permissions.

## Exact Git evidence

Dot `22e6920c7ee33f94dba38caaf6f8767e8699f61b` through #0832.
Twenty strict apply, whitespace and exact reverse checks, no #0631; #0693
uses its after-#0682 variant. See `trees.log`. The verifier asserts identical
prompt text outside only the runtime handoff arm, and byte-identical
runtime update/ACP text-overlap/tool plan/DTO sources.

| Core source | Before tree | After tree |
|---|---|---|
| Current `438d692256c7ba7816752ce707d71127a6ceed73` | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `b961bf23db1564becaba2b914073f6e1478b5889` |
| Current +#0799/#0805/#0811/#0817/#0822/#0827 | `2dab87de7aa3c01ed4ad62faa9503a44dbf26cab` | `82ae9ef07bbef6f3c1cd2224a7afffdf5ceabe97` |
| Historical clean `ef797c48ce4b10e39b821d90f50b45593b26ff4d` | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `ccb9aeb03ae3c2d791608e6a8c9aae08b89eba1b` |
| Historical full compatible 70-change Core series through #0832 | `9bd985f193f8559079a3cbc862a39d609399b34d` | `201f0e796c44b8f9865f4ccb089b19630d3dfade` |

Root's independent alternate-index checker also ran current with and
without its pending Core patches. No original repository or remote writes.

## Native ACP differential

Rust 1.100.1 with warnings denied. Compiled the exact prompt runtime arm,
ACP projection, UTF-8 overlap and tool-plan code and their real ACP
schema/serde serialization. The envelopes, broadcast ownership mix, and
notification sink were synthetic fixtures; no live ACP listener,
provider, approval/cancel race, full Core build, PSS or latency benchmark.

Each basis/variant had 2,688 runtime envelopes (1,792 admitted non-start,
192 checked projection or sink errors), 128 scenario series and 2/2
native unit tests. Shared clones for ignored events fell from 448 to 0 in
this fixture; admitted clones held at 896 and unique events did not
clone. Instrumented synthetic cloned text bytes went from 1,614,784 to
236,608 cumulatively (not peak/live memory). Identical framed notifications
and errors across all four bases and both evaluation orders:

`c34e56d88e857b1a90144161db58dc1e6733d9094ed2582e5eb01ab35b95fbed`.

Removing the session check or letting a second start replace the root
both failed the independent notification oracle, without relying on the
clone-count assertions. Reproduce with `python3 -B verify.py` and
`./run.sh` using current, current-pending, archive and bare `-before` /
`-after` labels plus `negative-foreign negative-root`. Temporary
indices and native binaries stayed in /tmp and were removed.
