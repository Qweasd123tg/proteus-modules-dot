# E2d62 Core: exact installed donor diagnosis (not admission)
Applies after the E2d61 Core process-host frame patch on the E2d58 Core tree.
- Incoming tree: ea979ebc3e5932cd83dc661d5235545ea7094249
- Outgoing tree: f523de928f04cc20e4a25ade87f7fa434da528f8
- Execution: private Linux feature only (private-installed-diagnosis). No new production command/handler or public ABI. The separately gated nonshipping fixture can call this helper.
- Preflight: caller supplies an independently admitted owner, immutable physical worker and known occupant UUID. The helper constructs the exact saved-slot ReadSeed, checks the effective selected profile and declarative export, binds the stock package executable using its existing policy, and adds only the closed private environment mode.
- Transport: same sandbox-aware ProcessSpec and E2d61 bounded strict one-shot; no raw child command, no retry, fallback, SDK writer or HTTP. Worker verifies physical installation and pinned store data. 12-second cap or shorter configured export timeout.
- Outputs: only a closed donor observation (ordinary, published-donor-receiver-unchecked); errors do not prove absence. Neither result asserts receiver validity nor grants access to mutate/continue the session.
- Verified here: exact forward and reverse tree IDs; git diff --check; Rust 2024 rustfmt; nonshipping fixture adapter applies on this outgoing tree. No native Core or pair runs in this lane; see integration evidence separately.
