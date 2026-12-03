# Desktop: clear provisional project paths in one catalogue pass

Base: Proteus-desktop `59b0a7d7521104f83038d99b46d8a9c2cfae42b8`.

The refreshed catalogue owns the workspace path for each listed session. Instead of scanning the whole catalogue separately for each provisional path, remove the matching map keys in one scan. Provisional paths for unlisted sessions remain available; authority, tab order, and identity are unchanged.

Apply with `git am /path/to/desktop.patch`. A clean copy reproduced tree `de7980f12e5f143f98d020da042e7ed1ee09e01d`; #1310 still passes apply-check on this result. Native Desktop: 1056 passed, 2 ignored.

Isolated optimized Rust probe with 5000 synthetic catalogue entries, 16 matching overrides near the tail and 2 unlisted overrides, 31 paired runs: median reconciliation 4.353 ms before, 0.274 ms after. With 1 match near the front: 0.413 ms to 0.307 ms. This measures only the project-map update, not opening a chat or refreshing the network catalogue.
