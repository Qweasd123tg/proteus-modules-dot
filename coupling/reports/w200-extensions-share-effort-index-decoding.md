# W200 · Model: one checked reasoning-step selection for demo and live actions

Extensions main 35aa975ae63bb1ff26965671550e1d261833e2eb, remote HEAD verified. Reviewed Dot through d580785908b1a58b8a18d8be21863ea8b18fdd0b. #0368 lazily builds renderer options, #0703 skips redundant fallback computation, #0890 changes ownership of demo model state. This change is the **receiving** side of a stepper action, not its list renderer or fallback policy.

Both demo and live handlers used their own copy of unsigned JSON index → cast to usize → select nth first-distinct effort value → borrow/read its value. Both now use settings::effort_choice, returning the advertised Value by reference. The helper checks whether the incoming u64 index fits usize rather than narrowing with as. In place of two independent conversions there is one. On a 32-bit target an input of 2^32 or 2^32+1 cannot alias the first/second option via wraparound anymore. This 32-bit consequence follows from the checked conversion; the native tests ran on x86-64, not a 32-bit machine. No public ABI change and no speed or memory claim.

Demo invalid choice still clears only the synthetic override, revealing the catalog default; live invalid choice emits nothing; duplicate option values resolve in first-advertised order, and a pending model change suppresses a live effort write as before.

Two mutually exclusive application choices:
- ready.patch: apply to current upstream as pinned.
- after-0890.patch: use after the earlier demo-ownership patch. Verified on the stack #0884, #0890, #0900, #0906, #0908, #0916; do not apply both variants.

Checks: forward/reverse git apply for both artifacts; rustfmt, strict rustc, 30/30 native unit tests on each side of each comparison. For the upstream pair used the source-matched fresh W198-Extensions base HTTP SDK (sdk tree 8e9ad2649c8f9bef2723f8e29ae465a22f727c46); the stack used its matching older optional badge-helper change (#0906), compiled on the otherwise same base in W192. 442 paired real protocol-4 sessions (416 live + 26 preview); all 1,350 frames matched. Repeated the same 442 on the stacked pair with the same digest. Independent oracle: 24 live writes, zero preview writes; direction/ordering and selected index, pending choices, equal labels, duplicates, default-only and invalid/null/negative/noninteger/string/huge inputs checked. No real model invocation or GUI was required. Detailed digest in wire.log; execute verify.py next to the four native executables to repeat.
