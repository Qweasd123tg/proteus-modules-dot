# A0017: Готовить diff только при реальном монтировании

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `src/ui/chat/patch.rs:61–122 prepare_tool_diffs; src/ui/chat/thread.rs::render_row/render_run; src/ui/chat/tool_row.rs:516+`

## Причина
Broad Chat repaint scans all expanded keys and parses/creates diffs for expanded stale entries whenever chain open, not necessarily viewport. Actual mounted body known later.

## Минимальная работа и срез
Move preparation to row/body consumption with preserved weak source identity and height event; retain existing folded entity.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
if row_body_is_mounted && expanded { prepare_diff_if_source_changed(key, source); }
// no parse for an offscreen expanded key
```

## Инварианты и эксперимент
App-level in scope, no vendor/editor/protocol. Preserve progress aliases, nested/animated reveal, diff height changes, source lifetimes, folded state, selection/anchors. 100–200 expanded apply_patch rows and 5 visible, snapshots replace 50–100 revisions; count parse/new calls, CPU/PSS and native parity. Isolated prototype agent investigating.

## Уровень доказательства
Source-backed path; actual large workload measurement pending.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 100 stale expanded patches, 5 mounted+overdraw: DiffView::new/set_patch 100→5 (−95% initial calls). Если позже посетить все, 100→100 cumulative. Реальная частота stale/offscreen требует профиля.
