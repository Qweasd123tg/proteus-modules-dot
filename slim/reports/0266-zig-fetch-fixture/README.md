# 0266-zig-fetch-fixture

[Patch](../../ready/0266-build-share-test-zig-fetch-helper.patch).

Base Desktop `1a049e3a8f449ab8ec85f99806b25c1127e18e33`. Tests only +19/−29 (−10). Use one fixture for mock Zig version, environment, fetch and cache output. Keep the different relative-cache fixture untouched. Exact apply/reverse; 17/17 tests on both sides and equal 22 command traces, eight prepare observations and 12 expected failures under test mutation. Py3.12, mocked Zig, no real toolchain or CI run.
