# ARCH179 Desktop: one owner for retained reply format

Reply owned a MIME string slice in addition to Role. Every production mount initializes that slice from media_type(role); no code changes it while the reply lives. Keep the role and the selected renderer ID. Use the already selected format from the current row when setting source, and use the same role-to-format mapping on sync. Remove the extra field and redundant old/new MIME-string comparison. There is no new API, slot or adapter.

The same row key does not by itself permit reuse. Role and renderer identity remain checked; Assistant↔Reasoning (both Markdown) still remounts. A user row becoming blank is still discarded during sync; a system row or an absent renderer still has the original plain fallback. Offscreen catch-up keeps the original entity when compatible; the Arc-identity fast path, source revisions, deferred route refresh, and readonly host remain unchanged. No changes to settings, drafts, attachments or permissions. The parked-reply logic in current Desktop is unchanged; only one fresh test constructor differs from the historical patch.

Net **−3 production lines / −57 production bytes** on all bases. Together with fixture initializer deletions, −4 lines / −105 bytes historical and −5 lines / −155 bytes fresh. One retained string slice removed from each Reply; no application RAM/FPS/latency claim.

## Evidence and limits

* Actual retained reply creation, update, renderer route selection, discard and reconcile source ran under Rust 1.100.1 with exact transcript Role/Entry, exact serializable Content, and the source helper bodies used by ContentView::set_source and refresh_source_context. Entity, subscription, host, paint and deferred-event facilities were typed doubles. No real GPUI window, plugin, model provider, Core server, packaging, or full app build. The independent offscreen pruning entry point was excluded from the fixture; it is outside the edit.
* 6/6 checks in six variants; **7,680 byte-identical traces per variant** SHA256 ab61c30124595c4fc75f002c698c9342d514c3c5b684ee18a84cedde0ba01290. Mixes role corrections, same/distinct Arc, blank and Unicode, replacement/disabled renderer, layout, direct sync and reconciled snapshot, stale row removal, readonly/streaming flags, payload MIME and revision. Seven compiling probes caught known bad changes: ignore role in sync/layout, ignore renderer ID, force wrong MIME, ignore blank guard, remove identity no-op, suppress deferred refresh.
* Full-index strict apply/check/reverse and rustfmt on latest, archived clean and full historical tree through #0855 (89 Desktop-targeted entries including canonical #0855 after #0849). The optional R18 fixup commutes in the historical tree. Neither original working tree nor any remote changed.

| Variant | Before | After |
|---|---|---|
| Current Desktop 60b0612f74337388fe4d42dd172a5083cd7d6db6, current.patch | 533ca65d278b52f9e08f4aeec408af3a7e9cf884 | ea0dbe98cf59ac63c1eed434bc6f63637708273b |
| Original Desktop 8814d334d39484e34da734d324d1e34ff415cc53, candidate.patch | b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 | 583d0a4cfd9986d82bc43e67f80d1a39fd0536af |
| Exact Dot d184da91263b9b8925d8b47b26dd2674b2bf4610 archive, candidate.patch | 6feeb3c4c77adcf2ccec8f11556e4a2a89997dfb | 1a83a2f74aa7d0b8978a973b870437b4f9058087 |
