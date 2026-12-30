# A0061: Не декодировать неизменную целую страницу просмотрщика дочерних чатов

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Android 11f74d3392d860ec3059b56e142a620bb7694d55  
**Пути:** `gpui-lab/src/ui/child.rs:191–285; remote.rs:1327 read_child`

## Причина
1Hz poll fully decodes ChildPage then same_document_rows, even unchanged.

## Минимальная работа и архитектурный срез
Keep bounded exact previous raw frame only after successful applied unpaged child, scoped by transport/root/watch/id/before and scroll revision. Equal full bytes -> Unchanged, still perform network/EOF/ownership/deadline/error checks.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
if same_scope && raw.as_slice()==last_applied_raw { return Unchanged; }
let page = decode_checked(raw)?;
```

## Инварианты, зона и эксперимент
Trade retained raw bytes vs repeated decode; no hash-only identity or stale auth, polling cadence unchanged. Duplicate tags/malformed/changed/older/clipped, late deny/error, root changes; 100 large repeat pages vs small/stream/discard, PSS+CPU.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 100 identical unpaged child polls of1MiB:100→1 full decode,100→1MiB parsed. Still100MiB transferred and exact compare~99MiB; +1MiB previous raw retention. Changing every poll no win and compare overhead.
