# ARCH182 Desktop: one accepted preparation snapshot per extension view

The native extension preparation gate retained the last accepted root revision in two independent fields: one scalar for native controls, and one copy inside the last raster (revision, scale-bits) key. It always wrote both together. Keep one pair and use the previous pair for both decisions. A different root revision invalidates fields and rasters; a DPI-only change invalidates rasters only. An unchanged pair neither rebinds editors nor enumerates raster owners. Initial and reset behavior is still an empty prior snapshot. Keep bitwise DPI equality, including signed zero/NaN payloads at the private gate. Inline SVG eligibility and reset/rehost/readiness contracts remain in their original callers.

Exact local type-size measurement on x86_64 Rust 1.100.1: Preparation **40 → 24 bytes**, alignment 8 unchanged. One duplicated retained revision/option and a redundant write removed; **−3 production lines / −52 source bytes**. No actual total DeclarativeView size, PSS, FPS, startup or server-time claim.

## Verification

* Exact Preparation module, existing native block prepare body, inline SVG gate through raster admission and geometry functions exercised in a typed/headless host. Raster owner operations, field calls, notifications, inline input and view lifecycle fixtures use doubles; no actual rasterization, paint, native window, worker, or network. Actual show/reset call sites verified unmodified, including wrapping revision and resetting preparation on reset.
* **12/12 on six versions**; five original preparation/inline-geometry tests plus independent coverage. **43,923 matching four-step scenarios per variant**, each checks ordered raster/notify/prune/fields and stale-inline readiness; SHA256 12cbd87e805b7fd0d0bdb9594af41d88e173e205d8f1982710cebeda70f32b0b. Includes hidden/no-paint steps, resets, stale or not-ready source, malformed SVG, inline↔block reuse, and u64 wrap. Separate tests cover unchanged visual raster scans, exact signed-zero and NaN bit comparisons while inline geometry still rejects unsuitable inputs. Eight compiling negative mutations caught. No assumption about a live extension having supplied invalid DPI.
* Strict apply/check/reverse, no whitespace errors, rustfmt on all three bases. All 95 Desktop-targeted archive entries forward/reverse with matching trees. Optional R18 commutes. No changes to original or remote repositories.

| Base | Before tree | After tree |
|---|---|---|
| Current Desktop 60b0612f74337388fe4d42dd172a5083cd7d6db6 | 533ca65d278b52f9e08f4aeec408af3a7e9cf884 | f6fb0289d25ad6a2a3f04bcd67595196aae0d0e7 |
| Original Desktop 8814d334d39484e34da734d324d1e34ff415cc53 | b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 | 7a8d99fb8b39af30bc322e882d0ad086b3de6b19 |
| Full archive cb78bd318abc14ec1cc026eecc8ff57e8052f46b through #0873 | 704201666809bf3076696f0cc151322275476717 | 76e59ef0098b8c45e3bc7ed6563ee6c8936504e4 |
