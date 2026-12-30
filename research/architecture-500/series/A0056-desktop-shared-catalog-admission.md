# A0056: Один приём каталога Core для окон общей связи

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `src/ui/workspace.rs:120; src/ui/chats.rs:878/895/926/963,1050–1086; src/ui/workspace/windows.rs:77`

## Причина
Each Workspace owns read and epoch; detached windows share CoreSlot but duplicate full catalog request/decode on identical SSE invalidation.

## Минимальная работа и архитектурный срез
Connection-generation authoritative immutable receipt + one in-flight read/dirty retry in WindowGroup. Local titles, draft, filters, Codex merge stay per-window.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let receipt = group.refresh(connection, reason).join_or_start();
if current_epoch { broadcast_current(Arc::new(receipt)); }
```

## Инварианты, зона и эксперимент
No protocol changes; same connection/authorization only. Preserve newest activity, omission vs deletion, stale responses, window closure last owner, new event during read. 1/2/4 windows,5k/50k catalogue, delayed/reordered responses; exact rows, requests/wire/decode/PSS.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 4 windows sharing exact concurrent catalogue invalidation,50k rows:4→1 GET and200k→50k decoded rows (−75%). Per-window local overlays remain; one-window control unchanged.
