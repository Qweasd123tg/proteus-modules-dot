# Plan: register the mounted read where it happens

`Plan::render` chooses Current or Always; the cache doesn't decide the route.
The sole Always caller no longer passes that decision into `Cache::for_view`
and recovers the same receiver via `Option<&mut Self>` only to call `always`.
Instead `read_mounted` registers that view before checking the cached result
or reading the authoritative plan. The Current branch explicitly releases its
lease before reading mounted entries. Page/Preview rebind and close still
release, a single unsubscribe still preserves the other lease, and the last
one still clears the attempt. Settings, view IDs, endpoint, cache key, age,
409 handling, retry gates, retained roots, permissions, SDK and wire are
unchanged. Two private Plan files, +8/−15 production lines.

## Applicability and rollback

One patch (SHA-256
`3467081e1768708c54594d22bd56a283c08f0dd113fdb4f34dee157357395b0a`)
applies with `git apply --cached --whitespace=error-all` and reverses to
the exact initial tree. Changed blobs independently match the tested sources.

| Base | Before tree | After tree |
|---|---|---|
| Extensions `cb20fdc002bda77c44e9e1041b15c18b7e4bd4f5` | `7914ffb417a3af972b70388800ad880877285366` | `3206f9f61284d675ff65c019c125ec697a35c7bb` |
| Extensions `a9a1b478530104319ee2ade4dd09c912d23bab68` | `d1056525568c8a27e011429b6a21a6823b9aa9db` | `fbc8750c1ae80cc89a1977f10aba9a8c1448006d` |
| Same historical base + 64 compatible Extensions patches, Dot `6d3b2b01b31d246aee3f629dabad13147337ffa7` through #0810 | `75b84d74ba3e31c870cc378c7aef40b9fcae1208` | `36c36c65e35f5fe6b579d6360c7fe4f4496ab18e` |

## Evidence

- Rust 1.100.1, offline locked `cargo fmt --check -p extension-plan`,
  `cargo test --locked --offline -p extension-plan`, and
  `cargo build --locked --offline -p extension-plan` for all six variants:
  36/36 native tests each, before and after. No GPUI or real Core/provider.
- Stock `tests/wire.py`, using the built worker, package manifest, and local
  HTTP fixture: 63 parsed frames in identical emitted order, canonical output
  25,777 B and SHA-256
  `8b3bd5028c91803e0cb1caaf040cdeb35b5231a7baab0bc4204717d46ddf98ee`
  all 12 times. Reads and command assertions include mounted views across
  windows and sessions, Current, Always, 409, recovery, delayed duplicate
  retry, and last-close invalidation.
- `python3 plan-wire.py <checkout>/tests/wire.py <staged-plan-package>`:
  17 emitted frames and precisely four scoped GETs, no writes, same
  6,711-byte canonical sequence all 12 times; SHA-256
  `deb4ac2bd6e46460079f81274785e3afcb8f15fb8d003070e8d0b7720cb2e2a7`.
  Same view ID Popup→Page→Popup, one holder vs none, independent Current
  window, refusal to retry through the badge, recovery through the popup.
  All observations use production stdio but do not exercise GPUI scheduling or
  the server's real history store. No speed or RAM claim.
