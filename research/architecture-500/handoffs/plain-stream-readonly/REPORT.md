# HOLD: transient typed plain-text HTML serialization (read-only owner-boundary)

Extensions remote main 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb; AGENTS read. Main plain.rs blob 8aca8a23…, measured cumulative accepted plain route d6bbb329835a5e2332959d5581e713c0ac7787c7 (same source as completed plain-pass fixture); escape.rs 8e9c5ca13a36a9f05f29f196e6c3e70c56355fa3. Desktop main 640c101dd84a7333fa5d7c69e92f236d7501d243 verified this cycle. No SDK/product changes, no numbered patch. Distinct from semantic text schema A0005/source prefix wire deltas: this proposal sends identical existing rich_text JSON, only avoids transient generated String.

## Actual data flow and reachable size
* `Desktop src/ui/chat/replies.rs` 57d0b600…: Role::User uses text/plain, Assistant/Reasoning text/markdown. Reply Content receives current visible page source. `src/ui/chat/replies/page.rs` 51fe8e0a… bounds text >32KiB into nominal 8KiB pages with bounded newline/grapheme lookbehind. Therefore 16–32KiB unpaged user paste is ordinary qualifying large path; do not treat 1MiB/4MiB synthetic direct extension calls as real current Desktop traffic. No proof other producer submits those lengths.
* Markdown manifest registers text/plain as content format. `packages/markdown-render/src/main.rs::Markdown::render`: text/plain drops prior Document cache, invokes plain::render. Actual links(source)? authoritative scan and parser supplies exact URL spans; original plain::render computes sizing/escape prefix, allocates full escaped HTML String (up to 6×source), ui::rich_text wraps owned String in Value. No new markup is user-controlled beyond existing escaped text.
* `sdk/src/ui.rs` f3b950e0… rich_text uses tight_string (into_boxed_str().into_string()) to keep allocation tight. `sdk/src/host.rs::show/show_with_keys` => `sdk/src/host/views.rs` 214f22a4… show_root/send_view then Release on Content; retains only delivery status, **drops generated root**. No need to retain complete escaped HTML in sender after output. Existing typed StringTable and SharedDiff use direct serialization/collect_str and show transient Content publication.
* Prototype reuses original links() exactly once and original fallback render_with_links with same span Vec, never skips validation or introduces new link rules. Only >=16KiB and no accepted links take typed transient Display/serde collect_str path. Write exact opening div, current byte-proved literal prefix, then reuse existing escape::push<ATTRIBUTE> in UTF-8-boundary ≤8192B chunks into one ≤49152B scratch String (created only if escaping needed), finally exact close. Link-bearing rows and <16KiB keep original root builder. No custom parser, no source/HTML cache; stream directly to serde_json escaped quoted string. Root wire exact type/id/html fields and order.

## Exact source fixture
Rust1.100.1 -O, CPU3, pinned SDK+markdown-rs1.0.0+serde_json1.0.152 release rlibs (same existing plain-full deps). Actual plain/escape source; candidate split actual render_with_links only in isolated fixture. 52 shape-size cases and 104 exact full View frames (legacy and content_render ACK metadata), including 7 source forms, UTF-8 boundary floor, NUL/CRLF/tab/BOM/quotes/entity-like text, link punctuation, wrong-case schemes, 16KiB threshold and ordinary 32KiB boundary. Root bytes identical, exact extracted View/ContentRender envelope and final LF identical. All tested frame lengths under existing Desktop 16MiB frame cap excluding LF. E.g. 32KiB literal frame 34,152B, dense markup 155,903B, all quotes 196,863B, link-bearing fallback 78,068B. Actual SDK uses buffered writer 8KiB and no outgoing frame cap of its own; do not alter framing, Desktop admission, oversized/failure/ACK behavior, context/sequence/source_revision or clipboard semantics. Existing absolute frame limit remains enforced on Desktop reader; no compressed frame or schema change.

CPU phase includes original actual link detection, root generation, serde_json::to_writer into equal 8KiB buffered sink (not wire I/O); 7 randomized A/A+B triples process CPU, medians µs. Full reference frame parity done separately. Synthetic >32KiB direct calls marked nonordinary.
| Fixture | Before | Stream candidate | Paired A/B | A/A | Wins |
|---|---:|---:|---:|---:|---:|
| literal 200B fallback | 1.437 | 1.461 | +3.95% | +2.51% | 2/7 |
| literal 8KiB fallback | 18.029 | 18.398 | +6.33% | +39.36% | 2/7 |
| links 8KiB fallback | 2015.32 | 2058.62 | −1.71% | +2.08% | 4/7 |
| literal 16KiB | 54.743 | 58.42 | +17.68% | +28.76% | 3/7 |
| literal 32KiB | 70.141 | 76.041 | +3.17% | +5.53% | 2/7 |
| Unicode 32KiB | 83.627 | 79.436 | −9.17% | +1.12% | 4/7 |
| quotes 32KiB | 581.867 | 497.66 | −10.7% | −13.53% | 6/7 |
| dense 32KiB | 462.135 | 451.295 | −10.19% | −2.1% | 4/7 |
| controls 32KiB | 215.095 | 205.7 | −2.9% | −0.64% | 5/7 |
| links 32KiB fallback | 658.267 | 668.267 | +1.52% | +10.51% | 3/7 |
| literal 1MiB direct | 2281.029 | 1937.943 | −5.65% | −0.65% | 7/7 |
| quotes 1MiB direct | 15594.2 | 13658.0 | −11.49% | −2.23% | 7/7 |

Memory phase 5 randomized fresh-process pairs VmHWM KiB after same buffered sink (not PSS/Pss_Anon); original root still in scope immediately after write, candidate no retained HTML. 32KiB literal 1684→1600 (−84KiB noisy); 32KiB quotes 1776→1652 (−124KiB). Exact payload HTML allocation avoided respectively 32,809B (no scratch) and 196,649B (49,152B fixed scratch); output buffers same. Synthetic direct 1MiB literal 3600→2604 KiB, quotes 8728→2592; 4MiB literal 9784→5668. **Do not count these multi-MiB differences as actual Desktop improvement** because current paged user route cannot send such raw body. No whole app RAM/CPU/FPS, no IPC savings; exact bytes unchanged.

## Decision
HOLD. Current ordinary path is deliberately bounded, width/escape-heavy worst-case saves only transient sub-0.2MiB in one protocol callback; ordinary literal and small fallbacks do not establish stable CPU improvement. Larger standalone/direct extension payloads demonstrate technical potential but no verified product producer frequency/cardinality. Require actual use case with multiple large HTML conversions before proposing SDK/API addition. If later approved, use typed transient SDK method only for addressed Content with same send_view and Release behavior, never skip parser/link validation, no partial publication after errors, preserve existing ACK/sequence/scope/limit; avoid a generic serializable-root escape hatch on non-Content surfaces. No forced patch, no duplication of previous semantic text or prefix wire work.

Raw logs and isolated source proof retained in this directory; no code changes.
