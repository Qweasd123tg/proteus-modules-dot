# A0021: Дерево счётчиков поиска по частям вместо пересмотра всех строк

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** TUI ce0fb189766649bf7780018b6e11c98e517b1fb9  
**Пути:** `packages/cli-rs/crates/tui/src/routes/session/find_view.rs:389 sync, 695 recompute, 890 reconcile`

## Причина
Each content flush reenlists all transcript parts, hashes cached Markdown sources and recounts plain prompts despite one changed active part.

## Минимальная работа и архитектурный срез
Per-key known/claimed count and prefix sum tree; recalculate only proven dirty parts; no assumption incremental regex match.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
counts.replace(part_key, exact_count(new_part, query));
let total = counts.prefix_sum();
```

## Инварианты, зона и эксперимент
Keep query/theme/link/shape/claim/loaded range fallback, linked title, dynamic claims, current focus and offsets. 50k searchable parts and 2MiB changed active part; exact matches/navigation and CPU; no search changes outside mounted relevance.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 50k searchable loaded parts (200×250) and100 single-part deltas: digest visits5 000 000→100; unchanged 128B source bytes hashed≈610 МиБ→0, changed 2MiB part recount remains; ~16 tree nodes/update. /find closed no gain.
