# ARCH158 / Models: one Pi usage codec

**Candidate**: [pi-usage-codec.patch](pi-usage-codec.patch), SHA-256 `938cee7fda60c795140a5dac90b181b714549e7c2d96fc7c9513133b33d5fdc9`. Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`; Dot stack pin `6e06a77a17c4581f6a866962e4674d6a523763eb`. No remote writes.

## What now has one owner

Pi's workflow/history restored the five canonical usage fields in `components/pi-runtime-js/messages.mjs`; its model slot independently wrote the same vocabulary in `model/pi-provider/response.mjs`. Now `components/pi-runtime-js/usage.mjs` owns both directions. The five wire spellings live once in that file. No new package/import from workflow into model, no change to the published model schema; the existing local `messages.mjs::usage` export remains equivalent. `model/v1.input_tokens` includes read+written cache tokens; Pi's `input` excludes them. Reasoning counts remain included in output, not added to total. Missing canonical counters still default on the Pi side; explicit zero reasoning survives; missing Pi reasoning still encodes as null. Legacy native headers keep precedence and original provider-specific cost/usage. No changes to streaming state, history, tools, auth, isolation, role/address selection or cancellation.

JS production **+36 / −21 lines (+15)**; one private wire owner replaces two independent declarations, not a whole-program shrink or memory/speed claim. The fresh, preexisting installer dependency lock is unchanged; staged installation copies **449 additional JS bytes** on each base.

## Exact apply / reverse

One patch works both ways; do not apply a second stack variant. The [full prior Modules order](full-stack.tsv) contains 119 predecessor patches; this includes `slim/fixups/0732-storage-one-prefix-inventory-after-0725.patch` and earlier alternates. No files besides the Pi codec and its two callers change.

| Base | Before tree | After | Reverse |
|---|---|---|---|
| Stock | `ad0bb0adfe25818db4d2ce3a698869889de3d700` | `e36fe545da1f1c7edd230f610fa26095808578c9` | stock exact |
| Full Modules stack through #0732 alternative | `67dc106310f05af86bbd65c4c1affcb37cb91be3` | `6bc8decfa28e76343b738688adb77d1f3cafc814` | stack exact |

A private Git index verified forward `--whitespace=error-all`, exact tested tree, rejected double application, full reverse to start. Installed Pi JS bytes checked against those Git indices; installer reused the identical pinned local SDK (15,535 files verified by inode in each prefix; no npm network). Node: 24.24.0.

## Evidence

- **57/57 Pi Node tests on stock before and after; 59/59 on the full stack before and after**, zero failures, skips or cancellations. Scope: Pi tools/provider, Pi Workflow, module-runtime JS fixtures.
- [usage-oracle.mjs](usage-oracle.mjs): **4,656 strict/serialized comparisons on each base**, one common SHA-256 `645f5be4aa054e2cdc418ab0759ccb4195fa2af9b7a74c647290fba8cea28dd4`. Compared incoming history/final replies and native outgoing conversion, cache read/write, absent/null/zero, exact property/counter evaluation order, legacy header precedence, large u32 boundary and round trips; witness canonical 100 input, 31 output, 13 read, 17 write becomes Pi input 70, total 131 and explicit reasoning zero.
- [mutate.py](mutate.py): four independent introduced counter mistakes caught on **both** trees (wrong read key, omitted cache write, omitted zero reasoning, double-counted reasoning). Temporary mutation copies only.
- [model-wire.py](model-wire.py): installed model worker, pinned SDK runtime fixture, Codex and Go implementation selectors, initial and resumed contexts in buffered and streaming routes, tool payload and native usage/header, host refusal of a stream delta. Per profile **14 normalized outgoing frames** on each tree (Codex 7,345 bytes `a33a93bac475d62be9566e7ec2bd15c53cd2623ebdaaa1724ae2331d7277dede`; Go 7,357 bytes `b9a718c885074a237fa570328c9a85208ca23aabac04c91c229a4554ede79619`).
- [workflow-wire.py](workflow-wire.py): installed workflow worker with real pinned Pi loop and local JSON-RPC fixture callbacks, four user→model→tool→model cases plus one deterministic cancellation while waiting on the fake model, per profile. Updates to usage anchors go through the ordinary workflow and emitted context estimates remain exactly `[[180,294],[7524,1725],[349,193],[15,28],[180]]`. Per profile **94 normalized outgoing frames** on each tree (Codex 106,425 bytes `3e9a4f304e047e93969761945c506fe71b4f6d7edbd3dd695cd346ac4c78605a`; Go 106,452 bytes `74579e9a7953872522f7341a4d9fe09cb88fdf6709ad567547c1fa041a214978`). Callback counts, ordering, checkpoint-before-tool, routed profile and cancel are unchanged. Only ephemeral paths/UUIDs normalized. Tool callback returns a literal and never runs a tool.
- No live API, account/config operations, Core, GUI, stock portable installation without dependency reuse, release/real-provider performance claim.
