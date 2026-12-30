# A0058: Вывести единственную проверенную регистрацию пакетов из первого кадра

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `src/ui/extensions/declarative/mod.rs:66–106 with_loaded/scan; src/declarative/manifest.rs:283–351 discover_sources_with/revision; src/main.rs`

## Причина
First registry access synchronously scans disk/manifests and legacy package revisions. Versioned generations already optimize recursive walk.

## Минимальная работа и архитектурный срез
For exact boot intent, start same authoritative validated registry admission on worker pre-window; first use joins result, generic shell may show pending rather than false empty.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
Shared<Pending|Validated(Arc<Loaded>)|Failure> prepare_registry();
first_use.join_or_poll();
```

## Инварианты, зона и эксперимент
No duplicate scanner or mtime shortcut, retain precedence/canonical path/generation/install rescan serialization, lazy if never needed, precise errors. Stock14/100 legacy packages, slow metadata, cold/warm and simultaneous install; UI thread blocking, first visible real message, total CPU/PSS; overlap only not overall CPU savings.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** One validated scan1→1 overall. GUI-thread synchronous scan1→0 if worker completes before demand; startup phase saving ≤min(scan duration, overlap). If registry mandatory same critical path no benefit. No CPU saving claim.
