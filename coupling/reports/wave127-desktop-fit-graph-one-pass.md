# Desktop: fit a graph without copying its node positions

Base Desktop: `e2613999c700290733060a9b447d72742e519c57`; checked existing ready patches in Dot `38feeda1be6276107b3a2f8f20d5b43e9ed63646`. Independent patch to `src/ui/extensions/declarative/graph.rs`. No dependency, protocol or cache change.

The graph's initial fit and the **Вписать** button previously created an owned vector of resolved positions and scanned it twice: once for left/top, once for right/bottom. The replacement computes both extremes while visiting the existing nodes once. Dragged nodes still use their local positions. No window bounds still leaves a pending fit untouched; an empty graph clears it. Zoom clamp, margin, node size, center formula and floating-point operation order for each extremum are preserved. This is the camera-fit operation, not steady-state panning or every frame.

**Rust 1.100.1, direct native test harness, 3/3 passed.** Compared the exact pinned and patched `fit` methods, exact local-position resolver, pixel conversion and node-size constants using inert geometry and state types, without linking GPUI. 62,200 A/B cases preserved the bits of both offsets and zoom plus the fit flag. Cases covered no viewport, zero-sized viewport, empty input, overrides, mixed signs, signed zero and extreme finite positions. The checked-in regression extends the existing graph test fixture to check its camera after dragging: zoom 1 and offset (150, 148) for a 500×400 viewport. The same assertions passed in the isolated fixture; the GPUI test binary itself was not run.

An allocator counter limited to one fit measured 1 allocation of 256 bytes for 32 nodes, 4,096 for 512, and 40,000 for 5,000 before; zero in each case after. Empty graphs allocated nothing on either version. These are synthetic helper measurements, not whole-app RAM, frame time, or GPU FPS. No Cargo build or GUI run. Pinned rustfmt and clean-index `git apply --check` passed.

Patch SHA-256: `27849d20d9fcd2d66ccd5c1e721ce5cf56ae0a13907711dd424add3374840ed2`.
