# A0035: Одна проекция дочерних агентов на родительский чат

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `src/ui/chats.rs:795–877; src/ui/chats/{child_labels.rs:37–67,subagent.rs:422,443,478}`

## Причина
Relevant accepted events refresh labels and each retained child document by repeated reverse walks of same parent history; catalog fallback also scans.

## Минимальная работа и архитектурный срез
One lazy parent-owned binding view/index compiled from relevant typed task rows once, with distinct precedence for label vs binding.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let bindings = ParentBindings::from_authoritative_rows(rows);
for doc in retained_docs { doc.sync(bindings.lookup(doc.identity)); }
```

## Инварианты, зона и эксперимент
Scope app-level; preserve UUID+native path+parent identity, task aliases, newest label vs earlier lifecycle, terminal/cat precedence, disconnect/rebind/eviction, no authorization inference. 100/200 rows, 1/10/50 docs, event and catalog changes; exact old outputs/cost and ordinary controls.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 200 resident entries/10 retained docs, worst 12 reverse scans:2400→400+10 visits/lookups (−83% allowing2 build passes), could210 if fused. Real hit positions/identity/fallback/index overhead unknown.
