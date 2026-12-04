# Reconcile the final chat-history window once per batch (B88)

Base: Desktop `80b2900c514c694345208111067547eba3a7893a`.

Ordinary history applies several list splices after the transcript has already installed its final window. Every splice previously cleared and rebuilt the same final key→row map, checked already-reconciled replies/disclosures, and ran the same image retention/pruning. The final-window state now reconciles at the first splice, exactly where the first reconciliation already occurred. Every native splice and per-splice folded-run layout invalidation still runs in its original order. Single changes still use the same handler with an independent reconciliation scope; mixed Codex history/pump phases are not combined.

- Exact History accepts a 200-row older page with two list splices: whole rows hashed 400→200.
- Exact History switches to a 4,006-row live snapshot with three list splices: whole rows hashed 12,018→4,006.
- Before/after GPUI TestAppContext draws retained stable row keys/pixel anchors, viewport bounds, splice/invalidation sequences, final order, and surviving image/disclosure/reply state, hash `262cd3f29d0cfcf2` in both `GPUI_VIEW_RETENTION=0/1`. Updated/None still do not rebuild the map; a later independent splice still does.
- 52 focused tests passed for each side and mode; the full patched Desktop test source passed metadata typecheck. Full app, GPU, HTTP and production image/renderer processes were not exercised. The fixture links real GPUI ListState and exact History/Transcript, exact changed pump/history methods, reply rebind map and sent-image retain; uses inert row draw, renderer payload and shared-image-prune counter, and excludes transport and desktop shell.
- Strict application to `b88start-desktop.index` and both orders with B41 reconnect and B70 pending snapshot yielded matching trees. No upstream edits or CI.

The timed fixture is the isolated application of the same per-window splice vectors with stable, prebuilt rows. No physical display/FPS or whole-app speed claim. `stress.log` holds the initial wall-clock stress data (all views retained); `proof.log` holds Linux thread-CPU measurements with at most one retained disclosure per 128 rows, two reply candidates per 128 rows, sparse image references, and a cold no-retained-state case. Each median takes nine trials; each trial replays 140–520 transactions. Full metadata-only check uses warm frozen dependencies. Reproduction: source the matching rust-local and desktop-build-env, then `PIN_DIR=/workspace/scratch/3ba0fff8d310/work-upstream-2315/fresh-1000 python3 native-fixture.py`.

| Synthetic final-window replay | Before, medians (modes 0/1) | After, medians (modes 0/1) |
| --- | ---: | ---: |
| 50 rows, one splice | 4.97 / 3.92 µs | 3.15 / 3.70 µs |
| 200 rows, two splices, cold | 19.15 / 15.13 µs | 10.68 / 9.15 µs |
| 200 rows, two splices, limited retained state | 21.16 / 15.05 µs | 11.23 / 9.41 µs |
| 4,000 rows, three splices, limited retained state | 470.72 / 329.38 µs | 103.80 / 101.83 µs |

Single-splice stress control (when all row presentation state is populated): 7.00 / 7.11 µs before and 6.45 / 7.06 µs after, with overlapping ranges. Actual displayed rows, keys and unchanged counts are the stronger evidence than isolated wall-clock or thread timing.

Применение: git am 0001-desktop-reconcile-final-history-once.patch
База: 80b2900c514c694345208111067547eba3a7893a
Коммит: 786dbbae87e8ce001a1887d9b925fb2afa184fde
Дерево: b083349ef51e875a773ef579f4c2daf18a3c74fc
Компонент комплекта: desktop
