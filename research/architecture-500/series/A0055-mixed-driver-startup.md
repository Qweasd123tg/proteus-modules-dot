# A0055: Развязать готовность драйверов и первого доступного окна

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `src/ui/workspace/startup.rs:181–244 boot_with_owner,246–278 restore_codex,299–353 restore_core; src/ui/workspace.rs:395 finish_startup`

## Причина
Boot waits all required Core/Codex resumes and Codex model list before whole Workspace ready. Fast focused Core can wait unrelated slow Codex.

## Минимальная работа и архитектурный срез
One generation-scoped progress channel; admit focused/required actual pane when driver lease+session ready, catalogue gates model-specific actions only; other loading panes explicit.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
enum BootProgress { CoreReady, TabReady(TabKey,Opened), ModelCatalog(Driver,Result), DriverFailed(Driver,Error) }
adopt_only_current_generation(event);
```

## Инварианты, зона и эксперимент
No API change. Never advertise unready lease or skip required restore. Mixed split 10ms/1000ms model/read delays both orders, first usable/all-ready, requests/CPU/PSS; single driver/fresh profile, errors/owner/close/cancel/order and choices.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Synthetic mixed restore Core10ms, unrelated Codex catalog1000ms current serial barrier≥1010ms→first usable Core10ms + common setup if no dependency. Up to1000ms fixture barrier removed, not native startup benchmark; all-ready/total CPU unchanged.
