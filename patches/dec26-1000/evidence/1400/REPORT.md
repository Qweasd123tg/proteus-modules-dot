# Execute detail live code clipboard ownership — source GO, native pending
Base TUI ce0fb189766649bf7780018b6e11c98e517b1fb9 cumulative root, exact current preimages read and AGENTS respected. No dependency on disabled Undo. No shared edits/build/push.
- packages/cli-rs/crates/tui/src/dialogs/execute.rs 8da4787c835eaf390572d05cccc64916bee351f7 -> 1abba98d348fa97e757454d99b86acf85ed41e6a
- packages/cli-rs/crates/tui/tests/all/tools.rs 87e4bdc4a72f5c7ce162047c3673f8dbd7ec88f8 -> 15c4792ad9395769e4d18587c712dceb55298878
- candidate.patch SHA256 ee161ec5609f040d7160ce9f9762d6c506060b137efcd89fb101c9a05696f2db, stable patch-id c870fe67df3a8c80506e52d2de81528c2fe472ef. Exact root apply-check passes.

## Reachability and minimum
Actual Execute tool row clickable in routes/session/tools/execute.rs (tool result, not disabled session.undo or terminal), handler captures Snapshot and opens dialogs/execute. Dialog installs unnamed TuiCommand::inline("c",copy code), "o" copy output, footer triggers same copy callback. Keymap policy filters named command IDs only (inline no ID passes); previous integration tools::execute_lists_its_calls_and_opens_the_dialog verifies reachable dialog and footer labels. New test executes actual c/o key actions with capture sink. No new command, permissions or enablement.

Snapshot.code already exact immutable Rc<String> from prior accepted source pane work. Live::copy_text currently deep clones entire String solely to end RefCell snapshot borrow before clipboard; no need to duplicate the code owner. Candidate local CopyText enum holds borrowed str for Given, Rc<String> for existing live code, owned String for unchanged output cleaner. Same callback uses text.as_str() and selection::put, whose NUL sanitization and sync destination logic are unchanged. Owner clone ends RefCell borrow before callback, no store borrow across it; exact original code bytes survive even if snapshot changes during callback, then Rc drops after action, no longer lifetime/cache/persistence. Original owner created by Snapshot::project/refresh from to_owned, never mutably modified. Given's borrowed static String and live output cleaned owned String remain semantically identical (trim, ANSI stripping, empty/None, error and success unchanged). Could avoid entire one full String allocation/copy without changing displayed layout, code content, clipboard API, behavior or wire. No added dependencies/unsafe.

## Source tests and measurements
Actual source Live::copy_text extracted both versions, Snapshot::cleaned_output and pinned OpenTUI strip_ansi_sequences; synthetic Live/Snapshot/Given fields relevant to selection. 224 code/output combinations exact incl absence, empty, Unicode/CRLF, NUL, ANSI, whitespace, completed/failed and Given. Direct pointer test new callback retains exact old String then mutates snapshot via borrow_mut; no borrow remains; original selected bytes intact and reference count drops. Native unit tests owner and output clone behavior; actual integration opens Execute tool using click and presses c/o, verifies capture exact UTF8/CRLF code and cleaned output.

CPU8 rustc -O source stage plus same selection::put NUL preflight, simulated borrowed synchronous destination (not native OS clipboard) and simulated test sink own buffer. No actual GPU, network, user clipboard/real session access. 7 fresh old/new pairs each 1 copy, source data synthetic valid UTF8 huge code not typical-size/frequency proof:
| size/target | old -> new median wall | peak VmHWM old -> new KiB |
|---|---:|---:|
| 1MiB borrowed | .959 -> .097ms | 4276 -> 3284 |
| 1MiB owning sink | 1.201 -> 1.136ms | 5380 -> 4284 |
| 4MiB borrowed | 3.654 -> .512ms | 13492 -> 9460 |
| 4MiB owning sink | 14.428 -> 4.628ms | 17596 -> 13484 |
One full 4MiB temporary eliminated independent of destination, source wall noisy (especially owning sink), no whole clipboard/OS/app speedup claim. CPU tiny one-shot not robust from schedstat resolution.

Ordinary 128B 131072 actions × 7 old/old/new/old brackets, NUL and no-NUL paths:
| path | median wall B/old | wall AA/old | CPU B/old | CPU AA/old | absolute old/new ns median (first old) |
|---|---:|---:|---:|---:|---:|
| live code plain | .497 | .786 | .479 | .842 | 73.2/35.6 |
| live code NUL | .890 | .974 | .887 | .883 | 132.4/119.7 |
| Given code plain | 1.010 | .986 | .999 | 1.000 | 24.8/27.9 |
| Given code NUL | .891 | .852 | .802 | .851 | 117.4/121.4 |
| live output plain | .978 | .996 | .972 | .981 | 891.9/925.6 |
| live output NUL | 1.003 | .996 | 1.000 | 1.015 | 981.9/984.4 |
| Given output plain | 1.064 | 1.039 | 1.000 | 1.000 | 27.7/29.0 |
| Given output NUL | 1.043 | .992 | .999 | 1.001 | 114.1/118.4 |
Tiny ns controls have broad scheduler variation; plain Given output ~1.3ns absolute apparent cost, CPU neutral, no material regression in unchanged paths. No performance claim for Given/output. No extra implementation needed.

## Native checks pending (parent-only serial gate)
cargo test -p opencode-tui --lib execute_copy_retains_the_exact_code_owner_without_a_snapshot_borrow
cargo test -p opencode-tui --lib execute_
cargo test -p opencode-tui --test all tools::execute_dialog_copies_the_exact_code_and_cleaned_output
cargo test -p opencode-tui --test all tools::execute_lists_its_calls_and_opens_the_dialog
Existing static tool output test remains unchanged. Native not run by subagent. Source GO if parent accepts explicit actual native fixture; no published/accepted count. Own disposable benchmark binary removed; exact source/patch/report preserved.
