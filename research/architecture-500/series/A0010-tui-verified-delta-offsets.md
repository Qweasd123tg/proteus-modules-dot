# A0010: Не разбирать дважды один проверенный SSE-фрагмент

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** TUI ce0fb189766649bf7780018b6e11c98e517b1fb9  
**Пути:** `packages/cli-rs/crates/store/src/payload.rs::{Payload::read,Hot::borrows,views}; crate Store apply_delta_with`

## Причина
Borrowable unescaped delta branch validates JSON then retains raw String; later UI thread parses again for borrowed slices. Real escaped/code chunks may not qualify.

## Минимальная работа и срез
Store checked UTF8 offsets and ordinal along with raw owner only for exact verified route. Typed decode fallback for new listeners, escaped/malformed or merge path.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
struct CheckedFragment { session: Range<usize>, message:Range<usize>, delta:Range<usize>, ordinal:i64 }
let slice = raw.get(range)?; // checked, no unsafe
// invalid -> existing fallback
```

## Инварианты и эксперимент
No generated/API/IPC change. Compare real fraction of qualifying fragments first. Test Unicode escapes, malformed/duplicate keys/tags, listeners midqueue, held merges, bytes/reconnect, exact source event semantics. 200k mixed deltas: decode calls, CPU/PSS and latency.

## Уровень доказательства
Narrow low-level parse architecture; no performance claim.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 200k валидных unescaped Hot JSON по256B: 400k→200k полных serde View parse (102,4→51,2 MB номинального input). Raw queue остаётся, для 3 ranges на 64bit ~48 B/event + ordinal; escaped/listened/malformed unchanged.
