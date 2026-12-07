# P5 / PR12: public external Hook/v8 lifecycle authority

Test-only. A real Node hook sends valid-shaped requests for a synthetic nested completion, input estimate, and local readonly lookup through existing public SDK helpers. The Core denies all three because a `turn_settled` observer has no nested model/tool authority. The test observes the expected ordered failures and then the next observer's Continue. A normal readonly tool in the **same** turn gets its ordinary result, proving that it was not simply disabled. No extra model/tool run is recorded; the normal reply remains in durable history after cold reopen. No changes to production policy, permissions, wire or observer behavior.

Real native `hook_runtime`: **12/12**. Exact Core (with previous order/deadline smoke and PR15 fence), test ELF, stock storage/reference fixture SHA and Node version are in [inputs](inputs.json). This is a public SDK lifecycle denial test, not a sandbox test of arbitrary Node code or proof of all new extension points.

```sh
cargo test --offline --locked --jobs 1 -p proteus-core --test hook_runtime -- --test-threads=1
```
