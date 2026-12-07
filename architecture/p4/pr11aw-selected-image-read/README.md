# P4 / PR11aw: Read an admitted historical image through selected HTTP

The selected runtime can serve a historical image only when it was provisioned with an immutable, verified attachment capability for that exact conversation. The selected HTTP path retains the existing token, origin, loopback and exact-alias checks, and no ordinary image fallback is used. The lookup uses a bounded content digest and checked MIME, never the donor's historical filename. A selected plan without the capability still has no image route. Ordinary HTTP behavior is unchanged.

The positive native witness uses the real selected HTTP listener. It reads a synthetic PNG through the client-facing endpoint with the original image path absent; no provider, image display UI, migration marker or normal launcher is involved. This proof is of the protected read seam, not yet independent Core decoding of a migrated attachment pack into that seam, nor the OpenAI/Anthropic request-builder path.

See [native checks](checks/native-check.json).

Only a read-only selected birth (zero admissions) can bind this immutable capability. In a writable session imported history could later be replaced; serving the original seed's image set without checking the current admissible view would be incorrect. The same birth, including its canonical seed digest and its session identity, is required.

Apply after AR Core tree `33941cf6c6fc8b0dfdb27110af0c9a9e33769955` and build with the same coordinated Core dependencies and the private-conversation feature. Exact positive filter:

```sh
cargo test --locked -p proteus-core --lib --features private-conversation \
  app_server::http::tests::migrated_text::selected_image::selected_http_serves_captured_png_without_legacy_path -- --exact
```
