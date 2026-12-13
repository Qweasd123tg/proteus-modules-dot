# 0223 — One physical SQLite journal row writer

Modules `cf544e6063cd434ccb28e4e56748aee6d0e74078`, patch SHA-256 `e80ec180a2416da4891da23b623a3a8a376c5d32ccb0d95c4cf00416f22296b9`. The two Conversation formats share physical header packing, append and conditional head update. They still own their separate validation, hashes, retry behavior, transactions and receipts. No data migration. Product +41/−44.

Both pinned native Record Store builds passed 26/26 tests (25 stock and one additional test). The new gate checked 32 pairs of exact stored rows and receipts against independent fixtures, 32 retries and 80 expected rejections per side. A separate SQL-only probe checked 128 failed CAS cases with rollback. This does not test the worker/stdIO, Core, or the complete workspace.
