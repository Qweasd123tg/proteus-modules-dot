# E2d63 Core synthetic fixture caller
This source-only patch applies to the exact E2d62 combined Core tree (`base-tree`).
Its only changed source is `app_server/startup/saved_owner/installed_fixture.rs`; compose with the separate E2d63 bounded runtime implementation before building.
- The pre-existing nonshipping Linux feature `private-installed-e2d56` guards the fixture. The additional exact fixture selector `inspect-two-turns` reuses the existing `inspect` worker request and the same verified install, donor/receiver and typed admission checks.
- There is no worker request for diagnosis or two-turn policy in this change. The worker still accepts the unchanged wire operations `publish` and `inspect` here.
- Only the already admitted synthetic selected writer enables the optional bounded follow-up. The request fails before bringing up ordinary HTTP if the stock owner is still ordinary. No public command, permissions, normal startup, or released behavior is altered.
- The prior `inspect` mode still takes the one-turn path. The existing E2d62 diagnosis and E2d56 publish behavior are unchanged.
- Verified: Rustfmt and Git diff checks passed; patch forward and reverse applied and reproduced the exact Git trees. No native test/build in this lane; composed tests are owned separately.
