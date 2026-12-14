# 0251-portable-read-observer

[Patch](../../ready/0251-build-share-compatibility-test-read-observer.patch).

## One read observer for Portable compatibility tests

Base Desktop `1a049e3a8f449ab8ec85f99806b25c1127e18e33`. Tests only +26/−62 (−36), no production changes. Seven copies of the test-side file-read interception become one context manager. Keep all assertions, scopes and file-read ordering.

Exact nine-hunk application and reversal. On Python 3.12.16 the whole compatibility test file passed 53/53 on both sides. All 193 assertion calls stayed unchanged; 45 observed reads and 16 selected reads matched. Removing or duplicating a recorded read still made all nine affected scopes fail as expected. No Portable build or GitHub workflow dispatch.
