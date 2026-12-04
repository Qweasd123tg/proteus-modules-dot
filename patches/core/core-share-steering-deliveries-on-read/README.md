# B72 Core: share read-only steering delivery snapshots

Owner `5f47abc619b0086c0a09ab52d82eb2e65f59977a`.
Patch `candidate.patch` for the runtime steering history and its three consumers.

Each checkpoint, review, or finalization reader used to clone every
previously delivered canonical user message under the steering lock. A
snapshot now shares a read-only Arc-backed vector. No allocation is
needed before the first real delivery. Appending a delivery, marking
an actually lost anchor, or assigning a pending response anchor is
copy-on-write only when a reader still holds that exact generation.
Read-only request weaving and response without a pending anchor keep
the shared pointer. Runtime callers still take independent point-in-time
views, use the snapshot after releasing the lock, and drop it at the
same boundary. Older snapshots cannot see later changes; a detached
generation is released by its last reader. The issued message IDs,
positions/ordering, delivery gates, stale-anchor behavior, payloads,
authorization checks, events and error strings remain unchanged.
No new user settings, capabilities or wire structures.

`run.sh` compiles exact SteeringModel construction, snapshot, request and
response methods plus the complete weave module using pinned Rust types.
The queue and event receiver are inert stand-ins with no actual execution
or transport. 5/5 tests: both existing failure-tail tests, old snapshots
held across await and real simulated edits/append/no-op, emitted event
parity, and 16 matched success/failure/absent-anchor/normalization byte
and error cases. Allocation and last-reader release probes use real
canonical payload ownership.

| Scoped allocation probe, 8 synthetic 128 KiB messages | Old → new |
|---|---:|
| One snapshot, requested bytes | 1,051,712 → 0 |
| One snapshot, allocation requests | 17 → 0 |
| 40 deliberately simultaneous snapshots, requested bytes | 42,068,544 → 0 |
| One snapshot **and** an overlapping edit, requested bytes | 1,052,264 → 1,052,304 |
| One snapshot **and** an overlapping edit, requested peak | 1,052,264 → 1,051,920 |
| Unique owner with pending anchor edit, requested bytes | 552 → 552 |
| Empty snapshot, requested bytes | 0 → 0 |

A real overlapping edit still makes one full copy under the lock: the
single-reader case chiefly moves the copy from the read operation to
the write. The isolated overlapping update by itself rose from 552 to
1,052,304 requested B; on the paired scenario the old snapshot was
already copied. Last-reader drop after detach returned 1,051,752 B
in the new path against 1,051,712 B before; the older rows are not
retained indefinitely. No claims about total Proteus PSS, real-world
frequency, software latency, or GPU.

`coapply.sh` strictly verifies stock and both patch orders with B50+B70+B71,
plus b72start queue tree e44d5579f8bea041bdf423b41296752429ae3a00
→ e67c98bc68ee189541fce5fb598c7c79ea4dd0f6. No upstream checkout/queue
changes; no publish, full Core suite, live backend, or Portable run.
The ~2.97 MiB temporary executable was removed.

Применение: git am 0001-core-share-steering-deliveries-on-read.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 45d6043c8688bfe66c3aa08b0007099a2c961930
Дерево: dda72467b741d40d289eed4deae7ecd05daf40c9
