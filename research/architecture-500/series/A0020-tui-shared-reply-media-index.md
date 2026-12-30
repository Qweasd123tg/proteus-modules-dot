# A0020: Одна классификация медиа на весь ответ

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** TUI ce0fb189766649bf7780018b6e11c98e517b1fb9  
**Пути:** `packages/cli-rs/crates/tui/src/media/model.rs:422 reply_media_for_part→reply_media_selected; media/scan.rs`

## Причина
Each mounted text row scans every text part of same reply; gallery repeats extraction.

## Минимальная работа и архитектурный срез
One reply-scoped classification indexed by content revision, ordinal, location/home; existence cache remains separate.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let index = media_cache.get_or_build(reply_key, content_rev, location, || scan_reply_once());
let media = index.for_ordinal(part);
```

## Инварианты, зона и эксперимент
First mention wins even missing, result ID order, gallery/path permission, stale existence and changes. rich_media=false unchanged. 1k text rows with duplicate/missing/remote video mentions, gallery parity; count visits, CPU/PSS, ordinary few rows controls.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 100 text parts each16KiB,40 mounted rich_media rows: reply-wide scans 4000→100 parts, 62,5→1,5625 МиБ nominal scanned input. Repeated unchanged generation 100→0 extraction. Async existence/dedup remain, off/default unchanged.
