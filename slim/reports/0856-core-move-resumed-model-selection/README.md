# ARCH179 Core: move the chosen model into a reopened session

An existing chat's validated model and reasoning settings already belong to the
restore operation. Pass them to the runtime directly instead of keeping that
owned pair beside its clone. New regular sessions still keep the inherited
snapshot until their runtime installation succeeds, then freeze the same
metadata. Delegated/scoped handoff, the path/binding and provider checks,
validation/read failures, registry update, write order, and failure after an
installed model are unchanged. No new type, public path, persistence schema,
permission, writer, or product tests. One file, **+13/−5** lines.

## Application/reversal

Current Core `438d692256c7ba7816752ce707d71127a6ceed73`; historical stock
`ef797c48ce4b10e39b821d90f50b45593b26ff4d`; exact Dot
`d184da91263b9b8925d8b47b26dd2674b2bf4610` through #0855.
24 strict application/reversal cases. The full historical stack contains 74
prior Core changes. Current pending order was #0799, #0805, #0811, #0817,
#0822, #0827, #0833, #0839, #0844, #0850. #0631 not included; optional
legacy fixes checked only on their compatible #0793 foundation.

| Base | Exact before tree | Exact patched tree |
|---|---|---|
| bare | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `45fb37062efbcd310b72252d1f9091f10c1e8eef` |
| archive | `f0aefef03a6c22813919e9549813d0dfe836dade` | `41d81531b22afc509c3ccb4da6ad7e7b750c6dd0` |
| current | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `6e089c1c3ec7ffa4fed756cc70014d19e42b6b7c` |
| current-pending | `f47215e40654e94be4a3e3856866f13e92829380` | `cc7f8b665b44936ff4726c14c312c80fa0e422ef` |

## Native evidence

Rust 1.100.1, actual selection restore and serde DTOs, exact path validation,
binding SHA-256, size-budget reader and disk loader, and the actual runtime
install method with Tokio locks. The harness supplies the immutable assembly
configuration, registry lookup outcomes and the in-memory metadata transport;
the profile files are real disposable files. This is not a whole Core/app
build, a real provider or real storage-worker integration, or an HTTP/GUI test.

On each side of four bases: **726** normalized scenarios and one dropped
waiter at a held runtime lock, **3/3** existing JSON length and digest tests.
Includes path/role scoping, new and existing chat, absent/stale/invalid
selection, provider mismatch/missing provider, registry failure, metadata read
and write refusal, exact 16 KiB metadata, oversized data, inherited scoped
and regular results. Every successful new write is byte-checked against its
previously captured selection. The input profile preference file stays intact.
The response/state/effect transcript digest was
`4297e8f54eacaab604e95395fc7ec599f06305ae5acd48ec14f3f1d093bbdadc`
on all eight native variants. Two negative controls, writing before runtime
install and skipping the new-session freeze, were rejected by the order check.

Existing metadata donor string reuse was **0 → 36** successful resumes with
the modeled metadata transport. Over six selected normal resumes, **123 →
105 allocation/reallocation requests, 6,984 → 6,492 B cumulative requested**.
That is three elided requests per profiled resume in this fixture, not a
timing metric or a change in measured whole-app memory.

Reproduce: `python3 -B arch179-core/verify.py`, then `bash arch179-core/run.sh
current-before current-after current-pending-before current-pending-after
bare-before bare-after archive-before archive-after negative-early-write
negative-unfreeze`. Product Rust extract matches rustfmt. Original checkouts
and remotes were not written.
