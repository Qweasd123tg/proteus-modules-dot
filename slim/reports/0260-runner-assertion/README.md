# 0260: Share the Cargo-only runner assertion

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. [Patch](../../ready/0260-build-share-cargo-only-runner-assertion.patch). Tests only +16/−31 (−15). Eight fixtures use one assertion for exact Cargo argv and no setup or metadata queries. Preserve special `--locked` handling and per-test environment checks.

Seven exact hunks, apply/reverse. The standalone fixture module passed 20/20 before and after. Instrumented replay matched 551 mocked subprocess calls and 538 assertions; nine mutation kinds repeated over affected cases yielded the same 147 expected failures. No Cargo, Node, real subprocess or release run.
