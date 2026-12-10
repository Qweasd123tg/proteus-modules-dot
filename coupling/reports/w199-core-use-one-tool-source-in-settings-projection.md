# Core – stage tool provenance once in the settings builder

Upstream Proteus-harness/Proteus-core f274f531d8b9a5412cfb65a19e4f67d5b0c92201. Dedup at Dot 10f097c6457276cd607805a79eabc248d479a6ea (939 ready). #0046 introduced compact merge rows but still stored an owned source label and separate owner; #0139 distinguished structured owners when labels collide; #0712 changed BTreeMap entry lookup. This change builds on all three, retaining the same warning strings and order.

Each pending settings row now references the original ToolSource rather than separately storing a generated label and an owner derived from the same value. Both the finished label and structured owner come from that one source. Rows superseded in the inventory do not build a label. The staged row shrinks 48 → 24 bytes on this x86_64 target. All changes belong to settings presentation, not tool registration, permissions, invocation or provenance assignment.

Native verification: clean forward/reverse git apply --check; exact upstream staging/merge functions, owner classification, diagnostic labels and the existing structured-conflict test compiled with actual shared contracts. 4/4 native test functions, including original overlapping-label fixture on both variants. 3,456 synthetic inventory/process/enabled configurations, both sides emitted exactly the same serialized rows and warnings, including colliding text labels for distinct owners, duplicates, empty source sets and indexed enablement. No MCP server, tool, GUI, or complete app was run.

Counting allocator (calls include realloc; bytes requested are aggregate, not live or PSS). On 1,024 unique tools, no conflicts: 7,266 calls on each, 463,742 → 389,510 B. Stress case of 1,024 inventory rows with one name: 2,057 → 11 calls, 187,292 → 82,634 B. Tradeoff: with a warning for each of 1,024 distinct tools, 10,347 → 12,395 calls (the registered-source label is also formatted for the warning), although total requested bytes still declined 736,958 → 718,022 B. No across-the-board latency or RSS claim.

ready.patch SHA256 f562122edef69b5cd5562b09cf4b36312ce9c3e7f1008e505ccee68eaa7c9535. verify.py and run.log included.
