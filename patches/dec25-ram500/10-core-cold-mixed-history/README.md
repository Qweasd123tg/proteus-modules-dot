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

The big case removed **31.87 MiB** at this process boundary. The first short-case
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
against the pinned dependency set. This is a type/build check, not a process-tree
benchmark or product test. Needed: full runtime tests, stock
Core+storage/GUI A/B on true cold mixed and control plain/warm sessions,
page- and cache-byte parity through publication, cache corruption/failure,
real navigation/ready/first-turn timings, and peak/idle PSS_Anon across the
whole process tree. A moved peak, a stock path with no eligible resident
canonical pages, or a material latency regression is a rejection.
