# Cold mixed transcript: share independently matched, resident user-text bodies

**Draft; not a claimed whole-application RAM cut.** Target: Proteus-core
`ae27db25edd2b7282f78f883093789c5dda95d36`. No public DTO, protocol, data
format, provider, history fingerprint, storage authority or app rendering
contract changes. Apply `mixed-user-owner.patch` from the Core repository.

## Why this path

On a paginated first open the remote startup view can hold both
`StartupHistory::Full` and its separately replayed `DisplayRows` through cache
publication. On a mixed archive the early all-plain path is inapplicable.
Transferring text from a temporary journal record into the displayed row
did not eliminate the independent copy in canonical history.

For the general journal renderer only, index borrowed, **resident singleton
user-text** candidates. At the moment an independently rendered row is emitted,
match part ID + message ID + exact bytes + role + phase and keep the separately
computed display date. Instead of retaining the independently decoded String,
the row uses the already immutable per-message `MessageParts` page, not the
whole history. Duplicate eligible part IDs are ambiguous; multiple parts,
non-user rows, named/bound messages, cold or already-loaded storage-backed
singletons, hidden scopes, modified text and small payloads are not donors.
The cutoff is 8 KiB per text and an eligible aggregate of at least
max(4 MiB, 128 bytes per canonical message). Neither cutoff is a chat-length
limit. Ordinary small, cached and certified causal paths keep their original
representation. Unusual late image/metadata updates can detach a shared row;
tool and reasoning row positions remain owned by the existing renderer.
Cache output, live window serialization and tool lookup use the same order
and schema. The private full/mixed rows happened to be equal-sized on the
tested 64-bit target (672 bytes); do not assume that for every target.

## Verification and boundaries

The focused regression covers byte-for-byte JSON parity, pointer identity
for eligible user text, phase, scope, named row and byte mismatch, duplicate
part identity, late image attachment, tool output, restored full DTO and
cold/reloaded page rejection. The source fixture uses independent decodes,
not clones of one heap owner. The benchmark below builds **two different
optimized Rust executables** from the actual journal/row implementations of
the base tree and patched tree. Its file reader supplies already admitted
synthetic journal records and no staged causal shortcut; a hosted search-card
row in each fixture actually precludes that shortcut in stock Core.
It does not start the storage service, run the strict validator, write a
real publishing cache, schedule a provider, or open Desktop. PSS_Anon
denotes only the renderer process. The timer covers projection, not output
verification. Anonymous peak is separately sampled every ~5 ms, so a faster
spike can be missed. Initial process PSS_Anon and end-of-render PSS_Anon
are also recorded. `big` is deliberately eligibility-heavy; memory is
not expected to improve on predominantly short or already-paged histories.

## Release A/B

Five alternating fresh-process pairs per fixture, five reads per mode, separate stock
and candidate binaries on Linux. Medians; PSS_Anon in MiB. Time below is wall time
of projection alone. The process peak across 5 ms observations and the
end-of-render sample had the same median to the precision shown, except the
short candidate (8.27 in both, 4 KiB apart).

| Input | Sampled anonymous peak, stock → candidate | Projection, stock → candidate | Shared rows |
|---|---:|---:|---:|
| 256 × 128 KiB user texts + 256 answers + 256 hosted tool cards | 67.02 → 35.15 MiB | 87.78 → 70.23 ms | 256/768 |
| 1,000 × 100-byte test bodies + answers/cards | 8.27 → 8.27 MiB | 35.85 → 44.11 ms | 0/3,000 |

The big case removed **31.87 MiB** at this process boundary. Its ~32 MiB
of user bodies alone already reaches the stock **32 MiB maximum for display
resume state** (`SESSION_STORAGE_MAX_DISPLAY_STATE_BYTES`); the fast remote
projection can decline that state before rendering. The isolated process
does not implement that upstream admission check. Do not extrapolate the
32 MiB fixture to a normal product session. For a native positive control use
128–160 × 128 KiB (16–20 MiB), confirm the **encoded full state** fits and
observe the selected path. The old "mixed6m1" fixture mixes lengths of
`history_mutated/append` user text alone and can stay on the untouched causal
path; it is a negative, not a positive, control. The first short-case
series was slower. A second, unsampled series pinned each process to the same
allowed logical CPU for **20 alternating pairs per fixture**: big 128.75 →
82.13 ms (median paired ratio 0.592); short 35.21 → 33.71 ms (paired 1.023).
Ranges overlapped and outliers were substantial; **no reliable short-case
speedup, no general low-latency guarantee**. All 100 output files (20 first
series + 80 second series, two fixtures) compared byte-exactly by fixture
SHA-256. UUIDs are generated once per fixture; recreating it may change its
checksum, not within-series parity. Data: `results.jsonl`, `timing.jsonl`.

Portable procedure (Linux, Python 3.11+, pinned Rust, with Cargo deps available):
```sh
# BEFORE and AFTER are clean checkouts of the pinned SHA; apply the patch to AFTER.
python3 verification/prepare.py "$BEFORE" "$AFTER" "$WORK"
export CARGO_TARGET_DIR="$WORK/target"
cargo +1.100.1 build --offline --release --manifest-path "$WORK/mixed_before/Cargo.toml"
cargo +1.100.1 build --offline --release --manifest-path "$WORK/mixed_probe/Cargo.toml"
"$CARGO_TARGET_DIR/release/mixed_probe"                  # regression
cd "$WORK"
"$CARGO_TARGET_DIR/release/mixed_probe" generate big.jsonl 256 131072
"$CARGO_TARGET_DIR/release/mixed_probe" generate small.jsonl 1000 100
python3 "$EVIDENCE/verification/pairs.py" "$CARGO_TARGET_DIR/release/mixed_probe" results 5 "$CARGO_TARGET_DIR/release/mixed_before"
python3 "$EVIDENCE/verification/repeat.py" "$CARGO_TARGET_DIR/release/mixed_before" "$CARGO_TARGET_DIR/release/mixed_probe" timing.json 20
```

Do **not** roll out on these numbers alone. The complete changed Core library and binaries
passed `cargo +1.100.1 check --locked --offline -p proteus-core --lib --bins`
against the pinned dependency set; a separate `cargo check --locked --offline -p proteus-core --tests` passed for the complete test targets. These are type/build
checks, not a process-tree benchmark or product test. Needed: full runtime tests, stock
Core+storage/GUI A/B on true cold mixed and control plain/warm sessions,
page- and cache-byte parity through publication, cache corruption/failure,
real navigation/ready/first-turn timings, and peak/idle PSS_Anon across the
whole process tree. A moved peak, a stock path with no eligible resident
canonical pages, or a material latency regression is a rejection.

## Native fixture and route gate (scripts prepared, not a native result)

Use the real `conversation` export in the pinned Modules binary. The legacy
`examples/performance/history-scale/clone_read.py` runner expects a
`journal.jsonl` and its default profile requests `jsonl`; it is **not** an
appropriate unchanged tool for this run. Current storage keeps a private
`.conversation` backend (SQLite family) and fences the writer. The fixture
here commits via the native worker's contract, releases its lease and closes
the worker: no journal/DB rewriting. The fake reference profile runs locally
without model calls. Its frame limit is the same 128 MiB as the pinned stock
example; the 32 MiB *display state* limit is a separate Core/Modules contract.

In a disposable harness directory, with no user sessions:
```sh
python3 verification/native_fixture.py create --core "$BEFORE" --storage "$STORAGE" \
    --reference "$REF" --output "$NEW_ABSOLUTE_SEED" --case mixed16
# Use a sacrificial seeded instance for admission, not the timed cold instance.
python3 verification/native_fixture.py admit --core "$BEFORE" --storage "$STORAGE" \
    --output "$NEW_ABSOLUTE_SEED" --case mixed16
```
The large positive has 128 independent appends of an exactly 128 KiB user
message, a short assistant reply and a unique hosted search-card. This puts
16 MiB of eligible text into 384 canonical rows. The smaller positive is
`mixed6` (48 such appends); `plain16` (no hosted records, 256 texts) and
`short` (100-byte users, hosted cards, 384 rows) are negative controls.
The source does not assume that a state fits because its body sum is <32 MiB:
it requires the real worker to return `DisplaySnapshot{projection:Some}`,
verifies every canonical identity, part and payload, checks the revision,
and records the size and hash of encoded state/rows. The current private
storage drops a display stage when `fold.payload_at_least(32 MiB)` or when
the final typed state exceeds its encoded bound. The hosted card makes
`CausalStage::note` reject the shortcut; final donor status still depends on
the actual decoded residency and path. If either state or donors are absent,
this benchmark is not a valid native positive.

For an **independent, untimed** proof of the actual branch, apply
`verification/native_witness.patch` on top of the candidate in a scratch
checkout and build with `--features memory-diagnostics`. Launch Core with its
own fixture config/workspace/`--resume-session` from `case.json` and absolute
`PROTEUS_MEMORY_TRACE`. Observe the completed history, not the first bounded
tail preview. Then feed the trace and actual Core PID (a single isolated
launch) to:
```sh
python3 verification/native_gate.py --trace "$TRACE" --pid "$CORE_PID" \
    --admission "$NEW_ABSOLUTE_SEED/admission.json" --case mixed16
```
This requires both a positive native storage projection and the later general
paged renderer sharing **exactly 128 rows/16 MiB** in that Core process;
short and no-card controls must share zero bytes. A failed gate is not a
performance result. Diagnose a validation fallback separately. For timings
and peaks use **stock and candidate without diagnostic instrumentation**:
isolated synthetic runs only, independent re-creations or stopped-worker
copies at the same path, cold and warm per build, representative
workloads, identical synthetic IDs, direct output/page parity and checked
tails/history counts, turn readiness, and tree-wide anonymous/PSS sampling.
The first HTTP/SSE tail preview can precede background publication: require
all 384 rows via paged reads and wait for publication before marking settled.
