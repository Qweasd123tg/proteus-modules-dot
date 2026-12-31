# Detached remote copy-last: source HOLD (depends on Undo V2)

Base TUI ce0fb189766649bf7780018b6e11c98e517b1fb9 cumulative root with exact Undo V2 preimages:
- `packages/cli-rs/crates/tui/src/routes/session/actions.rs` d45dab36aed91558edfad6ab80055a7e94833a32 -> 980a31906bfc14f69b5e6699537cce843701c0db
- `packages/cli-rs/crates/tui/src/routes/session/history.rs` 6af1d1300a65a17455611a79e67c044632f1bdfd -> 7d6352cbe15f426897da2f4a785ccf0fd744e13e
- candidate.patch sha256 03189573ee8fba99fe52b5bdb98a595d285c7fc992336cf1a7ee5496d171c055, stable patch-id bcc32434b40a6caf6e3766a79b761f43f8c7d850, exact root git apply --check passed. No product edits/build/push by agent. Depends on Undo V2 owned detached PagePick. Keep as research/HOLD not accepted count.

## Actual stage and invariants
copy-last dispatch `Scan::of(state, reply, None)`: borrowed loaded path remains unchanged. Remote historical pages owned by Scan finish: existing `reply` allocates full separate String from singleton Assistant Text or completed compaction, drops page, and clipboard callback accepts result later. Candidate selects only the consumed detached row through existing answer_owned; no mutation in store. Transfer String only when text is already exactly trimmed, >=64KiB, and capacity minus len <=64KiB. Otherwise allocate compact trimmed copy for singleton/compaction. Multiple parts use exact unchanged join_reply. No-text Assistant Some("") differs from missing/blank compaction None, both preserved. Unknown/running/failed/user return None unchanged. Boundary fallback, repeated cursor, order, requests, errors, cancellation, clipboard callback and public borrowed APIs remain unchanged. No pins, data/network contracts, unsafe or hidden limit changes. Explicit command and detached fallback only; not ordinary chat/stream start or full clipboard.

## Measurements
Actual generated types plus exact source Latest, Scan finish_with, page/older_with_kind, selectors extracted; rustc -O CPU8, fake owned pages preconstructed outside measured phase, no HTTP/JSON/UI/clipboard measurement. 3,984 selector/page order/split/boundary/duplicate/blank/UTF8/unknown/multitext/capacity cases equal, 2 pointer-transfer identities. Source bench phase 7 fresh old/new paired runs, 200 rows last match:

| Shape | Bytes | Median wall old -> new | VmHWM old -> new KiB |
|---|---:|---:|---:|
| singleton text | 1MiB | 632.359 -> 59.381 us | 3828 -> 2800 |
| singleton text | 8MiB | 5869.931 -> 96.550 us | 18152 -> 9960 |
| completed compaction | 1MiB | 589.259 -> 36.789 us | 5432 -> 5436 |
| completed compaction | 8MiB | 5087.340 -> 41.928 us | 27072 -> 26936 |
| padded singleton fallback | 1MiB | 571.736 -> 561.548 us | 3860 -> 3888 |
| padded singleton fallback | 8MiB | 5176.355 -> 5168.561 us | 18216 -> 18220 |
| mixed three parts | 1MiB | 925.627 -> 1170.173 us | 3804 -> 3804 |
| mixed three parts | 8MiB | 6296.264 -> 6645.714 us | 18132 -> 18136 |

Compaction peak setup serde DOM dominates HWM; do not claim memory win from compaction. The 8MiB text is synthetic, not frequency proof or whole app acceleration. OS VmHWM sampling noisy; exact one allocation/copy removal is source provable. No stable claim for fallback.

Ordinary 128B single-row batches 32768 exact fake pages, 7 old/old/new/old brackets (preconstructed, no allocation of input inside timed phase), schedstat CPU + wall. A/A noisy on host. CPU ratios B/AA reference: singleton 1.082 (A/A 1.000), padded singleton .923 (A/A1.077), mixed1.000 (A/A.953), empty1.001 (A/A1.163), compaction 1.335 (A/A1.113); see full summary/controls-v2 for padded compaction and nontext mix. Mixed large fallback and ordinary compaction apparent regressions insufficiently resolved. V1 had extra selector match on fallback and unstable ordinary controls; V2 avoids duplicate trim and selector for singleton/compaction, still fails strict confidence. HOLD, don't count/publish; no further refinement absent meaningful isolated ordinary verification.

## Native gate if accepted later
Added native unit remote_copy_moves_only_the_selected_trimmed_text (actual page source, staged boundary, pointer identity singleton+compaction). Run `cargo test -p opencode-tui --lib remote_copy_moves_only_the_selected_trimmed_text`, `--lib a_partly_loaded_session_reads_as_the_whole`, `--test all actions::copies_and_the_parent_report_their_outcome`; ordinary real A/A/B required first. Current native suite NOT run by subagent.

Artifacts build.py, main.rs, fixture.rs (source comment differs only from final patch), make.py, parity-v2.txt, bench-v2.txt, controls-v2.txt, summary.txt. Binary disposable.

### Final requested realistic mixed ordinary control
One more bracket series 65,536 detached single-row pages per timed batch, text 128/256/1024/2048B, distribution 65% singleton,15% multiple text parts,5% padded,5% unknown+text,10% compaction including padded. Actual selector + detached history path; input setup outside timing. Seven A/A/B brackets: median wall B .715 vs A/A .763; CPU B .722 vs A/A .758. No aggregate material regression in this distribution. However host A/A range .215–3.512 CPU illustrates unstable allocation/scheduler/cache effects; does not resolve compaction-only ordinary +33.5% or mixed 1MiB +26%. Native exact owner fixture remains pending, not run under shared slot. Keep HOLD and do not count. No more refinement.

Undo dependency reachability is now disproven on current TUI: local session.undo explicitly disabled. Root removed Undo V2; COPY remains HOLD and currently cannot apply its previous dependency preimage. Copy-last itself is supported; any future independent owner transfer would need its own proof and rebase without enabling Undo.
