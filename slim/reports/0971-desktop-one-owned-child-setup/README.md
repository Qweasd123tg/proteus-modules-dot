# ARCH198 · Desktop #0971 · One setup for three kinds of owned child

The backend, the catalog builder, and the catalog Git launcher each carried
their own copy of the Linux pre-exec callback. All three now call one private
`owned_child::configure` at the same point before spawning. It gives the child
its own process group and requests SIGTERM on parent death. The pre-exec body,
including propagation of errno on failure, was the same in all three places.

This removes **18 production lines** (+22/−40, −632 source bytes) and two
duplicate unsafe blocks. Each owner still chooses its program, arguments,
environment, streams, timeout, and cleanup. Extension launching is intentionally
separate: it also handles the lease descriptor and rechecks parent identity.
The patch does not change public APIs or attempt to fix the pre-existing
fork-to-signal-registration race.

## Patch evidence

Desktop `f00a3739aebe3b2aed6db43e5212dc491823747b`, historical base
`8814d334d39484e34da734d324d1e34ff415cc53`, Dot
`82b9ba50671535ed04dca64cf154ce2d1611b5e8` through #0969.
Patch SHA-256: `4a78e43ed0f3a1bbb708559b868c07bce688cfbf5509ca9b9606e26d7f4218f0`.

| Route | Before tree | After tree |
|---|---|---|
| Current | `6e0ab12e796228dfbeffaa7728c5f3c81f2379b0` | `afcbd13a4c64273e85f3e16b31acc02fa2022ff4` |
| Historical pristine | `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64` | `73d0c27a440ebc294be7de41a064262f8a92bcb7` |
| Historical + 123 Desktop patches | `feae4cb86b02bb6d27a7531e8c764a1df9295f75` | `c72acce9b4183f15a870881962aaead76d256e2f` |

Strict forward/reverse and whitespace checks passed on all three routes.
Reversing the entire stack restored the exact pristine tree. The three
launch owners, new helper and capture tests matched byte-for-byte across
corresponding variants. Each main.rs gained only the private module
declaration. Rustfmt passed on current affected files with child traversal off.

## Native scope

Rust 1.100.1 ran **9/9 tests on each side**, using the actual backend module,
catalog build runner/capture and Git run/run_to_file functions. Two stock tests
checked bounded log capture and inherited writer shutdown. Seven fixture tests
covered ready and failed backend launches, preferred-session and profile
selection, token redaction, build success, child errors, empty or missing
commands, stdout/stderr capture, and Git input (absent, empty, UTF-8, binary)
and cleanup.

Each side executed ten Linux fixture processes (3 backend, 2 build, 5 Git).
After exec each independently checked its process group against its PID and
read back SIGTERM with PR_GET_PDEATHSIG. The ten-row traces were identical:
`dffa2a8a2a32c70c822fbc9360cf029a846b1ac0b28bbbf8417c429b05b74a38`.

Synthetic child executables, temporary workspaces, and a fixed origin parser
were used. No live backend, network Git, actual package build, full Desktop
build, GUI, deliberate parent death, or timing/memory measurement. The tests
verify the configured signal, not delivery under a parent-exit race.
