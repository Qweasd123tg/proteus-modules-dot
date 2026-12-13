# 0211: Git — one projection for branch names

Base Extensions `0576e5bc046deae3cdd4d59fedceb5d9df8ad499`. −19 product lines, +4 test lines. The stock Git process reads branch data from the deferred SDK cache and does not get unique ownership of the JSON value. Remove that unused projection while retaining branch ordering, picker/menu payload and reuse of its label vector. The test for a unique JSON string address instead checks independent labels and release of the raw shared value. No change to public SDK or endpoints.

Four isolated test builds (stock and patch, each also with #0203+#0206) passed 24 existing tests and 3 local fixtures each. All 515 menu/picker cases matched byte for byte, 676,560 bytes. See [native run](run.log) and [source apply checks](preflight.log). Tests exercised queued SDK results locally, not TCP or a full app; no speed/size claim for a product binary. Git apply/reverse also checked with #0209 in the stack; native matrix did not require that Files patch.
