# 0284: One exact command check in Core's conformance tests

Base Core `67be9d73c1344135ec857bf2859345179a103679`. [Patch](../../ready/0284-tests-share-core-conformance-command-check.patch). Tests only +29/−50 (−21). Share exact Cargo argv and fixture inventory/reference counts across 15 scenarios. Four source-only scenarios still assert no runtime environment settings. Non-equivalent modes retain their separate assertions.

Fifteen exact hunks, forward/reverse. 29/29 Python tests before and after, identical 606 mocked subprocess calls and 810 combined assertions. Eleven deliberate mutation kinds yielded the same 431 expected failures and diagnostics. No Cargo, live process, or release build.
