# A0047: Разделить статическую регистрацию команд и живые условия

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** TUI ce0fb189766649bf7780018b6e11c98e517b1fb9  
**Пути:** `packages/cli-rs/crates/ui/src/keymap/mod.rs:701–765; crates/tui/src/features/commands.rs:97–145; dialogs/palette.rs:83; prompt/submit.rs:58`

## Причина
Slash/palette/submit each traverse layers, build hashes/rank metadata, sort and unshadow.

## Минимальная работа и архитектурный срез
Retain exact registration order/ownership static projection by generation; reevaluate enabled/reachable/alias shadow at every live query and submission.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let descriptors = registered.get_or_build(registration_generation);
let visible = evaluate_live(descriptors, current_context);
```

## Инварианты, зона и эксперимент
No cached authorization or mode. Preserve layer/hold/builtin order, disabled/reserved /clear, /model special args, dynamic plugin conditions, focus. 2k commands/100 layers,100 queries; projection construction and CPU/PSS, exact menu+dispatch.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 2k stable registrations×100 key queries: static rank-build/insert visits200 000→2000, order construction100→1. Dynamic enabled/reachability/shadow reevaluated, context-dependent ordering may remain.
