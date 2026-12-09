# Context popup: leave ownership of the rendered tree with mounted views

**Status: validated, locked native Context package.** Extensions [`9b9334bd89178befdd56abb57e3757fe5f511477`](https://github.com/Proteus-harness/Proteus-desktop-extensions/commit/9b9334bd89178befdd56abb57e3757fe5f511477). One production file, [`packages/context/src/main.rs`](https://github.com/Proteus-harness/Proteus-desktop-extensions/blob/9b9334bd89178befdd56abb57e3757fe5f511477/packages/context/src/main.rs), Git blob `fbcb84d9e96fce7c733629721d964a2c0fac0019` → `cefa8ead4c70c70662b467933d347cab1839853b`. No Desktop, Core or Modules changes.

Context caches a JSON widget tree in an `Arc`; the SDK already keeps the tree while mounted. The [SDK close path](https://github.com/Proteus-harness/Proteus-desktop-extensions/blob/9b9334bd89178befdd56abb57e3757fe5f511477/sdk/src/host.rs#L867-L878) drops its shown root after the close callback, but Context keeps its separate strong owner on an idle chat until the next read or `run_settled`. Replace just the secondary owner with a `Weak`: still reuse the same tree if the addressed view is shown, the exact session and usage key match and a mounted view owns the tree. A new view still fetches. The small serialized cache key remains; the rendered tree and its nested buffers no longer have a cache-owned strong reference. No wire/layout/feature checks or invalidation rules changed.

**Done:** Exact source SHA verification; strict forward/reverse Git apply and byte comparison, Rustfmt clean. Standalone Rust 1.95.0 `-Dwarnings` A/B compiled the exact popup and key logic with an inert mock for the view store and HTTP: original 1/2 with the sole intended retention assertion failing, patched 2/2. A mounted rerender reused the same root, the last simulated unmount released it, and a new view still fetched. This standalone used cached serde_json 1.0.151 and anyhow 1.0.102; it is not the locked SDK or a graphical test. **Locked native A/B:** Rust 1.95.0 and the exact original Extensions lock (serde_json 1.0.152, anyhow 1.0.104) on Linux x86_64. Exact Context and SDK production sources, with exact other workspace manifests and placeholder targets because only the selected package was compiled. On the original tree, the genuine SDK handler rendered via the synthetic localhost API, reused the identical root on a mounted lookup without the server, processed an ordinary addressed close, and failed only the final ownership assertion: the now-unmounted root was still alive. Patched with the same diagnostic fixture: **6/6**. Removed the fixture and rebuilt the production patch with the stock package suite: **5/5**. The original and patched rendered view frame matched byte-for-byte. The unit-test binary uses the native SDK handler and production rendering; this did not launch the installed extension as a separate process, start Desktop, or measure application PSS or FPS.

**Repeat the locked acceptance gate** in a fresh temporary checkout of that SHA, using Rust 1.95.0, an isolated Cargo target and the unmodified lock. `close-probe.patch` is diagnostic only: it calls the SDK's existing command handler via a test accessor and observes the actual root with a weak pointer; its HTTP server listens only on localhost and serves a synthetic response. It launches no models and touches no user sessions. It checks ordinary addressed render/close and same-view reuse without the server. The baseline must fail specifically at the final tree-release assertion, not due to HTTP or host setup.

```sh
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0
cargo +1.95.0 fetch --locked --target x86_64-unknown-linux-gnu
git apply --whitespace=error-all close-probe.patch
# Baseline: expect just the targeted final retention assertion to fail.
cargo +1.95.0 test --frozen -j2 -p extension-context --bin context \
  last_context_popup_close_releases_its_rendered_tree
git apply --whitespace=error-all context-popup-owner.patch
# Candidate, with the same fixture and all existing package tests.
cargo +1.95.0 test --frozen -j2 -p extension-context --bin context
git apply -R --whitespace=error-all close-probe.patch
```

Production patch SHA-256: `68ed31d8bdb63ca54596700ddab51cf381de92d4c1ae32a9f3b753550d11aff9`. Test-only patch SHA-256: `f9d40f555b7579a0e95d6fce79eeb0fdf0a1e1189631f54f982bafd7f90d3f33`. Original lock SHA-256: `321ab2dd5866021789c9d825e1e637ef98ad192e7212ddadf01747a22bd234e6`.

[Патч](../ready/0348-extensions-context-popup-borrow-mounted-tree.patch) и [диагностический тест](../diagnostics/extensions-context-popup-close-probe.patch) публикуются отдельно.
