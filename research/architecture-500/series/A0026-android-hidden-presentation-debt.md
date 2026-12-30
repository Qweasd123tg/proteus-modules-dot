# A0026: Отложить построение скрытого транскрипта при непрозрачной панели

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Android 11f74d3392d860ec3059b56e142a620bb7694d55  
**Пути:** `gpui-lab/src/ui/mod.rs:757–777; ui/link.rs:557; ui/transcript.rs Chat::replace`

## Причина
After fully opaque Appearance fade render skips visible transcript, but every watch still projects it.

## Минимальная работа и архитектурный срез
Authoritative Thread still updates and processes effects; mark presentation dirty when no consumer can observe it. Rebuild from latest state before reveal/layout.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
if fully_opaque && no_projection_consumers { update_model_and_effects(); mark_dirty(); } else { project_now(); }
```

## Инварианты, зона и эксперимент
No protocol changes; maintain logical anchor/page/detail overlays, force materialization on any action/callback needing rows, preserve queue/auth/completion. Test background streaming then close/settings, pager, pending/late detail; count projection/layout and native view parity.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Fully opaque settings60s at2 accepted watches/s: projection work120→1 final on reveal (−99,2%), model/network and effects remain. Delayed final rebuild/anchor state, visible normal unchanged.
