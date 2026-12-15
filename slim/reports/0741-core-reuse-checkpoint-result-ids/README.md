# ARCH159 · Core example: one identity for a tool result

Core `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, Dot `34f4575553ae64dc5bd52bd41a98a56494c9bfa7`. Candidate only; neither original checkout nor a remote was changed.

The Python Workflow example reserves message and part IDs before the checkpoint for each accepted tool call. After receiving the result, it used to create a second pair of random IDs, then immediately overwrite both with the reserved pair. Pass the two binding IDs into the result constructor instead. One file, **+6/−6**: eliminate the second ID owner and two writes, not a code-size claim. Context IDs and reservations made before the checkpoint are unchanged. Preserve the invocation, configuration, tool/error validation, checkpoint and model order; this is not a change to Core policy, tool permissions, or production workflows.

## Native proof

`probe.py` drives the shipped Python worker over Component v1 stdio with a synthetic local host, model, and inert in-memory tool callbacks. It checks that every result uses its previously reserved pair **in the next model request and the eventual accepted transcript**. It also compares request-only context, message ordering, both checkpoint ACK shapes (revision and no revision), registered-tool delivery, and normal plus refusal branches (wrong fixture result count/order/type, host checkpoint failure, a model response when the round cap disables tools). No account, backend provider, user files, external data, or real tool execution.

Per variant: 136 workflow runs (120 completed, 16 expected errors), 3,193 callbacks, 315 checkpoint proposals, 359 reservations, 188 tool callback batches and 335 observed results. UUIDs are nondeterministic on both sides. Requests, responses and exit status records match exactly after substituting UUIDs by first-seen token; before substitution, an independent oracle checks UUIDv4 form, uniqueness and binding reuse. Across two rounds on each of stock, candidate, #0735-series stock and #0735-series candidate:
`45273542e6568ca4b750d54508c7f257d43bb9f0f5e985475ccf8f3a72a35d3d`.
A generated extra message ID or extra part ID in the result constructor each fails the independent “next-model canonical history” check.

`count_calls.py` wraps the same worker with the Python call profiler; it does not replace the real UUID generator. An ordinary run with two context chunks and five tool results uses **24 → 14 calls to `uuid_string`** on both clean and stacked trees. The 14 retained calls are four for context and ten for reservations; only the ten immediately discarded IDs go away. Its normalized I/O checksum is unchanged at `a559a75ea494a83a3824f3e024234cd6f381c9a44cd5aa6945332e2ba099770d`. This is a count of removed work, not a wall-time, CPU or RAM estimate.

The protocol envelope matrix from ARCH157 was also run restricted to the agent worker: 76 starts (6 accepted, 70 refused; two ordinary calls and 24 local callbacks) per variant. Exact 50,033-byte startup/invocation trace across all four variants: `288ec53ab71dce859960f9f8fcf11c5fa62c17b5609dbfb63583d0b8cd6cd540`. No Rust Core integration binary (module-swap/hook-runtime/process-agent tests), live model, real tools, GUI or application benchmarks were run.

```sh
for variant in stock chosen stack-stock stack-chosen; do
    python3 -B probe.py "$variant"
    python3 -B probe.py "$variant" profile
done
```

## Exact Git proof

`trees.log` records 15 forward/reverse pairs. `verify.py` checks the exact files and modes of the tested worker, checkpoint helper and component transport, candidate-before/after order equality, reverse to the original tree and zero whitespace errors. The 54-change Core series includes #0726, #0729 and #0735. #0631 is not part of the stack, #0693 is the #0682-compatible companion, and optional corrective patches remain optional.

| Before | Stock tree | With candidate |
|---|---|---|
| Clean Core | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `d31d80f50236e718dc982f7921d2cae7825b2cb9` |
| Core series through #0735 | `5518491a120b0a1b25a1d27b37cb5424bc4a2c3c` | `6f9c762d4460d1821c93bcfcda9dd4b2d2c5536c` |
| With optional H/B | `e1114e4d40a50f9db8a0bf5535e440fe340db7c7` | `7181053c8d4020a6581d473700d80cb91e152602` |
| With optional H/B/O | `dced3040b1bf95c9335be0bd841a9f7f47f95e6f` | `a9c4dc56a247bcff579c1ae664cb0c163cdb13ec` |
