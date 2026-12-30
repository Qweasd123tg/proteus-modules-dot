# A0048: Не декодировать одинаковые неизменяемые миниатюры параллельно

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** TUI ce0fb189766649bf7780018b6e11c98e517b1fb9  
**Пути:** `packages/cli-rs/crates/tui/src/media/files.rs:456–506; media/tile.rs:457–485; media/viewer.rs:1288`

## Причина
Picture path independently loads/hashes data, decodes and creates native image for same content+target in filmstrip/tile.

## Минимальная работа и архитектурный срез
Share only in-flight decode by verified immutable content hash and exact decoder target; weak/native reuse while consumers exist, no new permanent LRU.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let key = (verified_hash, exact_decode_profile);
let pixels = in_flight.join_or_start(key); upload_weak_reuse(pixels);
```

## Инварианты, зона и эксперимент
Do not share mutable files or unverified lazy refs; preserve semaphore, cancel/error, zoom full-view separate, resize/generation. 32 duplicate 8MP refs vs unique and corrupt/changed/resize/cancel; pixel hashes, reads/decode/uploads, peak encoded+decoded.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 32 concurrent identical encoded4MiB +4096×2048 RGBA source, target256×128: read128→4MiB, decode32→1, cumulative source pixel work1024→32MiB. Existing decoder cap2 means nominal simultaneous64→32MiB full decode buffers only, target payload4MiB→128KiB if weak share proven. Different target unchanged.
