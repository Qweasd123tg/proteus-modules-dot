# TUI architecture sketch: certified live text dirty evidence

Status: experimental source draft only, not an accepted DOT patch. No native compile or timings taken. 
Base: TUI proteus ce0fb189766649bf7780018b6e11c98e517b1fb9 plus exact #1302 rebased candidate
(messages.rs preimage eb496b4e35c7faf97982359565b7db9e1817eca8). Requires #1302.
Patch: candidate.patch, sha256 146456263854dd40959bb46f6d6ce92e0a3be44c8fc76cecab7c980a1eeb298c.

## Proof and limits

- Store Touched::CONTENT and exact message_keys / changed_messages stay unchanged; consumers are transcript sync/patch, plugin host, Find and permissions. 
- Log's extra evidence is only for batches containing one exact address; broad log.message poisons it even for the same message, all/reconnect and structural/status/pending/info/permissions/catalog/children invalidation keep normal paths. Added Log unit test covers coalescing, broad before/after, mismatching part/session, handoff and reconnect.
- Existing #1302 cached text count only when cache already belongs to active wide assistant; exact ordinal is count−1, physical index from existing reverse lookup. No use of unreliable incoming ordinal. The code's only append closures are push_str or append_run push_str. Nonblank before append stays nonblank; assistant not completed/retry/error; raw journal and event sequence unchanged. Cold/blank/late/absent/short/non-text paths remain broad.
- TUI grouping maps Text to no group; branch nest only removes tool rows. Successful proof skips whole assistant shape hash; exact sole mounted row uses physical lookup and same TextPart.update implementation. Otherwise retains old sibling refresh. Find, pinned rows, usage tokens and force invalidations stay on previous fallback. Keep existing trailing hints/revert update.
- Broader sibling elimination is NOT certified: claimed tools can do work on each refresh, rich media can observe completed async existence checks, and there may be local external dependencies. Native integration must confirm exact widget/selection/anchor/Find/plugin parity before extending.
- Verify borrow checker on isolated native compilation; no generated API/ABI/IPC/pins/app branches modified.

## Targeted native gate and benchmark

Cargo from packages/cli-rs; CARGO_BUILD_JOBS=1. Run store unit test text_append_is_only_evidence_for_one_unchanged_address_per_batch and TUI list/replay native tests. Add controlled headless source event fixture with a wide assistant: >=256 mixed parts, text start, first nonblank append (broad), repeated same text append, interleaved tool state/second ordinal/end/clear/replay (broad), active Find/pins/settings, duplicate/replaced message, plugin claim, media async and scroll. Assert unchanged store history, shape/projected rows, rendered terminal text and hit/selection/anchor behavior, and absence of direct route on mixed batches. 
A/B same release binary treatment variants (old and new), 1k and 4k prior tools, 2MiB evolving text, tail viewport as well as multi-mounted siblings. Instrument number of shape calls, examined parts, Row::update visits and CPU; report phase and whole session separately, lightweight controls for short messages and offscreen active row. No claim until measured.
