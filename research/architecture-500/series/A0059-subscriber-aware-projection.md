# A0059: Не создавать SessionChanged для нулевого числа законных получателей

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `src/ui/chats.rs:850–868; src/ui/chats/session_projection.rs state/changed; src/ui/extensions/declarative/runtime/scopes.rs:180–205; src/ui/extensions/host.rs:170; src/declarative/manifest.rs:55`

## Причина
Producer materializes frozen Update/State metadata/tool Arcs then subscriber applies scope/manifest/event cursor acceptance. No-listener payload is wasted.

## Минимальная работа и архитектурный срез
Register concrete live session typed update-class interest tied to bootstrap/lifetime; producer skip only if prove nobody can consume. Unknown scope conservative old path.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
if interests.has_legal_recipient(session_key, update_class) { emit(build_existing_update()); }
```

## Инварианты, зона и эксперимент
App internal no wire change. Preserve manifest tool positional splice placeholders; bootstrap/read ordering, scoped identity/permission, rebind/removal atomic, inactive/dynamic scope fallback. 0/1/20 scopes and200 rows, snapshots and stale IDs; per-recipient exact captured updates, projection/callback/Arc counts.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 1000 eligible events,20 scopes but zero legal recipients:1000→0 Update materializations, up to20k callbacks→0 only if existing broad subscription emits them. If no scopes old callbacks already0; verify unmatched frequency and positional placeholder behavior.
