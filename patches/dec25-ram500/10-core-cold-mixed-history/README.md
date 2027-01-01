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

## Native Core/Conversation correctness pilot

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
Each fixture creates closed `TurnOpened → HistoryMutated(append) →
TurnSettled` turns, using the native storage contract. The large positive has
128 exactly 128 KiB user messages, short assistant replies and unique hosted
search cards. It has 16 MiB of candidate text within 384 canonical rows.
The smaller positive is `mixed6` (48 closed turns); `plain16` (no hosted
records, 256 texts) and `short` (100-byte users, 384 rows including cards) are
negative controls. A native append-only mixed6 seed returned no projection:
`DisplayWriter::{discards_terminal_history,finish_projection}` can decline
a journal made of only Append records once the equivalent canonical display
payload reaches the separate **4 MiB page budget**, even when some messages
contain hosted cards. Closed-turn fixtures avoid that bulk-import special
case by recording real lifecycle facts, not changing or bypassing the cap.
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
tail preview. Then feed the trace and actual Core PID (one isolated cold launch) and the
separately admitted fixture receipt to:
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


### Executed native checks

Both stock and patched ELF binaries were built from the pinned Core base with
`cargo +1.100.1 build --locked --offline --release -j1 -p proteus-core --bin proteus`.
When swapping checkouts under one reusable target, Cargo initially offered an
identical stock artifact. That output was rejected. Invalidating only the
Core package's release products and checking its new compile and ELF digest
prevented a false A/A result. Same real Modules
`2d8220093ce7c48328e663cfd858d8e7a21ae3dc` Conversation worker and same local
fake reference binary for both sides. Evidence (including full hashes):
`native-parity.json`.

| Fixture | Admitted encoded state | Transcript rows | Verified HTTP pages per launch |
| --- | ---: | ---: | ---: |
| Mixed, 6 MiB bodies | 6,335,976 B | 144 | 6 |
| Mixed, 16 MiB bodies | 16,895,473 B | 384 | 16 |
| No hosted cards, 16 MiB bodies | 16,844,639 B | 256 | 11 |
| Short with hosted cards | 131,057 B | 384 | 16 |

For all **16 independent Core starts** (one cold explicit resume and one
repeat per fixture per ELF), full `GET /history` was byte-identical between
variants and launches within each fixture. All **196** bounded
`GET /history/page` reads matched those exact displayed rows and the
per-launch revision. Check order, user/assistant IDs, text and timestamps,
and validate hosted card IDs/status. The real storage still reported every
expected canonical row and the same logical revision after both resumes.
This is not a physical SQLite byte comparison or a proof that a repeat
hit the saved cache. Run with a fresh isolated output:
```sh
bash verification/native_series.sh "$BEFORE" "$STOCK" "$CANDIDATE"     "$STORAGE" "$REF" "$NEW_PILOT_DIR"
```

### Diagnostic branch witness and calibrated headless memory result

An independent release ELF compiled with only the extra diagnostic witness
and `--features memory-diagnostics` exercised the general paged projection
**before HTTP ready**. On cold resumes it shared 48 rows / 6 MiB and
128 rows / 16 MiB for mixed6 and mixed16 respectively. Plain16 and short
shared zero. The four separately checked repeats did not enter the cold
path. Diagnostics were **disabled** in every performance comparison;
see `native-witness.json`.

The serial comparison pinned the workload to four logical CPUs and the
observer elsewhere. Each of six balanced blocks per fixture ran two stock
and one candidate cold/repeat pair (144 native starts total). Each cold
run restored a byte-identical seed at the same locator with no application
display cache; repeat used the generated cache. OS pages were not flushed.
The identical SSE history window was checked in all starts. Process-tree
PSS includes Core and its storage/reference children, no Desktop or Python
observer; peaks are sample-aligned sums, not sums of per-process maxima.
The driver waited 6 ms between startup reads and 18 ms during idle, plus
observation overhead; sample gaps fluctuate and brief peaks can be missed.
There was no swap.

Approximate MiB, median of stock-block means → candidate median. The
paired delta compares the candidate with the mean of the two stock starts
within that block and is not the difference of the two marginal medians.
A/A is the largest absolute difference between stock starts within a block.

| Cold fixture | Anonymous peak through first SSE history | Paired Δ / max A/A | PSS peak through first SSE history | PSS idle |
| --- | ---: | ---: | ---: | ---: |
| mixed6 | 29.53 → 27.87 | −1.03 / 2.71 | 68.40 → 69.84 | 54.47 → 58.59 |
| mixed16 | 47.09 → 43.56 | −2.89 / 7.00 | 82.03 → 84.30 | 55.00 → 58.61 |
| plain16 | 49.98 → 50.30 | +0.15 / 28.50 | 87.79 → 93.15 | 55.67 → 59.43 |
| short | 13.10 → 14.15 | +1.02 / 2.10 | 50.68 → 55.12 | 52.59 → 56.09 |

On mixed16, anonymous peak is lower in 5/6 cold blocks, but the median
paired reduction is smaller than the observed A/A range; peak total PSS
does not fall. Idle anonymous memory is essentially unchanged; idle **total
PSS rises in 6/6 blocks on all eight cold/repeat scenarios**. The increase
comes from Core's file-backed pages, not the storage workers or an increased
anonymous heap: +3.57 to +4.17 MiB median paired Core Pss_File across the
eight scenarios. The candidate ELF file is only 24 KiB larger, so that
does not identify the mapping or cause of additional observed residency.
No stable first-history latency improvement; mixed16's marginal medians
507→497 ms mask considerable A/A noise (up to 284 ms) and a +42 ms paired
median. All results, including negative/warm controls and coverage:
`native-ram-readout.json`.

**HOLD.** The supported product route really reuses the bytes, but this
removes neither a large reliably measured headless peak nor total PSS in
the tested workload. Do not count it toward the user's 500 RAM cuts or
port the isolated −31.87 MiB result to the product. Still untested: the
Desktop-selected provisional resume/scroll path, GPU/FPS, first real model
tool turn, multi-client concurrency, and cache corruption.
