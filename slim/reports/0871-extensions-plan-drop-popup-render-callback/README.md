# Plan extension: cached historical popup owns its concrete rendering

The saved-plan cache is keyed by the accepted attempt, and its mounted popup used a unit key. But the caller supplied a free-form `render(snapshot)` at each call. Production always supplied the same details renderer (an alternate JSON adapter existed only in the lifecycle test). The saved projection now calls the existing `presentation::details` itself; it no longer advertises substitutions the cache could not distinguish. The main route simply publishes the returned root. The keyed `MountedPopup` helper and the separate current-turn/preview/setting routes remain unchanged. As before, a badge can populate data without building a popup, popup builds are lazy, only mounted views strongly own the root, and a new attempt owns its own root. No new slot, retained state, crate dependency, HTTP request, retry, access or wire change. **+4/−9 product lines, +14/−19 test lines**. No claim about whole-app RAM or speed.

## Exact application

One patch, no predecessor or alternate. Three Git whitespace-strict round trips returned exactly to their source trees.

| Source | Original tree | Patched tree |
|---|---|---|
| Latest `cb20fdc002bda77c44e9e1041b15c18b7e4bd4f5` | `7914ffb417a3af972b70388800ad880877285366` | `4e6d70bcbc95a04e9869669c7456008051d863f3` |
| Historical bare `a9a1b478530104319ee2ade4dd09c912d23bab68` | `d1056525568c8a27e011429b6a21a6823b9aa9db` | `6efe45c961353da0329fa6716527f13ea91e2f90` |
| Historical with 74 applicable published Extensions patches through #0865 (Dot `9bffe22c99705fff0b6452272e3402965a45fb91`, excludes optional fixes) | `e9c177a23af47a0e190f3672e761c9057d4cbd5c` | `372cd3c5399787f367a8b1c7968ea61d589e0ec6` |

Patch SHA-256 `36fbd3a7f808eed919550e9c92aebcc8adcf3632bf7cc93b49ad6674c65b8b72`.

## Evidence

- Offline locked Rust 1.100.1 formatting, build and native `extension-plan` tests before and after on the exact three staged trees (**216/216**, 36 per build). The lifecycle test now examines the real widget and root pointers: sibling/reopened views reuse one root, after the last strong owner it expires and is rebuilt, and a new attempt renders its new text while the old root remains readable. The separate keyed-cache test still refuses to call its builder on a hit.
- [`popup-wire.py`](popup-wire.py) drives the real Plan process over stdio with a read-only loopback server. It distinguishes the current window from the historical popup, checks badge-only cache population, sibling/last-close behavior, direct versus encoded effective steps, UTF-8, blank/unknown stages, ignored malformed rows, empty success, 409, unconfirmed updates and recovery. Twelve repetitions (four per source tree): 10 exact frames / 6,040 UTF-8 bytes per run (SHA-256 `8363c5351d7e5fa7747d0312828a74ad88d7b92dbbceccedaf7c1223e24f2f73`) and six identical scoped GETs (query-record SHA-256 `04ed1d4c07bf0936225af284c449df5bd8a9c180f713e4fcf8d381adf9a0957d`). The process sends no session-setting or open-document commands.
- The published #0814 rebind/retry probe and stock Plan wire suite also ran twice on each exact binary. Per run, the #0814 probe's 17 frames and four queries had identical canonical SHA-256 `deb4ac2bd6e46460079f81274785e3afcb8f15fb8d003070e8d0b7720cb2e2a7`; the stock 63-frame normalized trace matched SHA-256 `8b3bd5028c91803e0cb1caaf040cdeb35b5231a7baab0bc4204717d46ddf98ee`. No graphical app, provider, or production Core server was used.

Repeat from each checkout, then apply the patch and repeat:

```sh
cargo fmt --check -p extension-plan
cargo test --locked --offline -p extension-plan
cargo build --locked --offline -p extension-plan
mkdir -p "$RUNNER/plan/bin"
cp packages/plan/extension.json "$RUNNER/plan/"
cp "${CARGO_TARGET_DIR:-target}/debug/plan" "$RUNNER/plan/bin/"
python3 -B /path/to/popup-wire.py tests/wire.py "$RUNNER/plan"
python3 -B tests/wire.py --wire --packages "$RUNNER"
```
