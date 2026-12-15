# Git extension: one commit author widget

The commit diff and the graph inspector both decoded the same raw record fields (`author`, `email`, `time`), built `person`, and admitted a numbered GitHub noreply avatar independently. They now call the single private `widgets::commit_author` projection. The diff still has `inline: true` and shows `email  ·  time`; the inspector still omits `inline` and keeps its existing copyable email row separate. Unknown author/date semantics, strict email recognition, omitted avatar fields, and JSON field order are unchanged. The dedicated graph rows and branch log retain their distinct typed projections. No change to SDK, stored data, document routing, query arguments, admission, cache lifetime or permissions. **+20/−23 production lines**, zero product test-source changes. This is consolidation of one display rule, not an app RAM, FPS or latency claim.

## Exact application

Same patch without a predecessor or alternative. Both application and reversal use Git's whitespace-strict checks.

| Source | Original tree | Patched tree |
|---|---|---|
| Latest Extensions `cb20fdc002bda77c44e9e1041b15c18b7e4bd4f5` | `7914ffb417a3af972b70388800ad880877285366` | `2d3a241e81a5aab25a213ce73765fe8a68791626` |
| Bare archived base `a9a1b478530104319ee2ade4dd09c912d23bab68` | `d1056525568c8a27e011429b6a21a6823b9aa9db` | `bd41148aca500c95e4b044a8bac951770bca1ea1` |
| Same historical base + 73 applicable published Extensions patches in Dot `73981633fd844eadc42c9e85c0a3a6e01a3958de` (through #0859 for this repo, no optional fixes) | `6c11cab273c7499a9f42c9bc7fb7561d00334c3f` | `e9c177a23af47a0e190f3672e761c9057d4cbd5c` |

Patch SHA-256 `0cfec0e0d07e245b5c76870d7a2f981fef213f982e0cd0726a4d94565a88dc2f`.

## Evidence

- Rust 1.100.1, offline locked build, formatting and native `extension-git` tests on all six builds: **682/682** (latest 114+114, archived bare 112+112, archived stack 115+115). Each binary used for the behavioral comparison was freshly built; the builds rerun for the narrow probe matched the recorded ELF hashes.
- [`author-wire.py`](author-wire.py) drives both actual stdio document surfaces of each binary with a read-only Core substitute on loopback. Eight cases cover standalone normal/noreply authors, uppercase host and bot login, maximum unsigned account ID, malformed/absent/legacy fields, empty identity, UTC date and epoch, compact inspector vs full-only older backend, and a 403 inspector reply followed by an independent valid diff. It checks exact key omission, person layout, preserved email copy control, immutable full-ID summary promotion, existing legacy cache reuse, no outgoing write/open, and the HTTP order/address/auth/inspector header.
- Two repetitions per ELF: each has **16 byte-identical selected UTF-8 stdout frames** (33,827 bytes with LF separators; SHA-256 `f8f203c5ce0315b61bea86b3e5200a1581dd7d32eca09b9e374db89db94df4fd`) and **30 identical GET records** (SHA-256 `058683a5135cda9a29e370111a9a1971fece47b11cefbf95e8b0acd02c35effe`). GET records hash session, endpoint, commit ID and inspector header; bearer token and log options are independently asserted. The synthetic service never invokes Git or an external avatar lookup.
- Separate published #0825 graph oracle and stock Git worker wire assertions repeated twice on each binary; the graph oracle retains 9 selected projection frames and 9 read requests, including page/state/error cases. Stock smoke is judged by assertions, not by equality of incidental async emissions.
- No real Core, native GUI, Git checkout, or external lookup was exercised.

To repeat from each source tree (then repeat with the patch applied), using an isolated warm Cargo target and stand-in runner directory:

```sh
cargo fmt --check -p extension-git
cargo test --locked --offline -p extension-git
cargo build --locked --offline -p extension-git
mkdir -p "$RUNNER/git/bin"
cp packages/git/extension.json "$RUNNER/git/"
cp "${CARGO_TARGET_DIR:-target}/debug/git" "$RUNNER/git/bin/"
python3 -B /path/to/author-wire.py "$RUNNER/git" tests/wire.py
python3 -B tests/wire.py --wire --packages "$RUNNER"
```
