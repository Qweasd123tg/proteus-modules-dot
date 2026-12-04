# B71 Core: move the admitted task text through its final root handoff

Exact owner `5f47abc619b0086c0a09ab52d82eb2e65f59977a`.
One file `crates/proteus-core/src/core/runtime/turn.rs`.
Patch: `candidate.patch`.

The admitted reservation already owns its presentation text. After publishing
the input event, runtime only uses these bytes to build the root AgentTask.
Move the string and trim possible spare capacity with Box<str>, preserving
the exact capacity that the previous clone returned. The subsequent
reviewed workflow call owns its task, and runtime does not need a task
after that call. Move it in instead of copying it again. Necessary copies
for TurnOpened, steering/turn-start visibility and actual review attempts
are unchanged. Reservation identity, message, intent, images, admission,
cancellation timing points, journal, hook policies and event bytes are
untouched.

## Native bridge evidence

`run.sh` extracts the exact two changed task expressions and the pinned
reviewed_workflow module, using the real Contracts types. It does not
compile/run the whole root runtime; the reservation/cwd/TurnOpened capture
around those expressions is a headless inert fixture. Workflow and review
have no tools, external services, or model calls. 2/2 tests, with 160 paired
task input seen by the workflow and reviewer, wire-visible result/event bytes, diagnostic error,
and output string-capacity outcomes, plus 16 metered pairs. Scenarios cover
no-hook path, one review, a failed review, and a continuation
with another attempt; workflow failure, optional TurnOpened copy, Unicode,
whitespace, multipart, empty and a long 256 KiB prompt. A deliberately
overspared reservation still produces a compact task.

In the checked no-review bridge with a tight 256 KiB input, peak requested
allocation above the entering reservation was 787,712 → 263,408 B. With the
TurnOpened fixture it was 1,049,872 → 525,568 B. Each path dropped two
262,144-B text allocations and the 16-B cwd clone (524,304 B total),
including every measured normal tight review case. Overspare trimming
may itself realloc. The proof meters the handoff and inert review, not
live end-to-end runtime, diagnostic toolchain, process RSS or PSS.

`coapply.sh` checked strict stock, both patch orders with B50, and the
complete b71start Core queue from 2be42b0cbba9276088c36d55d16dc7ce266e6635
to e44d5579f8bea041bdf423b41296752429ae3a00. No source/index changes,
publishing, full Core, live backend, or Portable tests. The ~2.95 MiB
temporary executable was removed.

Применение: git am 0001-core-move-admitted-task-text.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 0d95973de2d091d7577c1a0123ad4364dc524e3d
Дерево: f55d6d735a60382efd5600e1d0852281ef159927
