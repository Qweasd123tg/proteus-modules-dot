# A0015: Объединить подсчёт закодированного размера и сериализацию

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c  
**Пути:** `tool/file-tools/src/util.rs::collect_lines and related reply encoding (verify exact path before patch)`

## Причина
Collector accumulates decoded String and counts escaped JSON bytes near cap, then serializes. A large line may be read several times solely for output length proof.

## Минимальная работа и срез
Encode while collecting, with line checkpoint/rollback and exact byte budget; use existing small fast route if advantageous.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
let mark = sink.position();
sink.write_escaped_line(line)?;
if sink.len_with_footer() > budget { sink.truncate(mark); finish_truncated(); }
```

## Инварианты и эксперимент
Allowed file-tools scope; preserve whole-line behavior, footer, UTF8, CRLF, invalid bytes, errors, cancellation and exact JSON. Compare 1/20/large legal lines incl escapes/Unicode, actual bytes and PSS/CPU; no dependencies/pins. Reject if latency shifts to ordinary path.

## Уровень доказательства
Hypothesis pending source-exact fixture.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 800 КиБ допустимого literal output: separate decoded collected body819 200 B→bounded row scratch, одна условная дополнительная whole-body scan/encoding pass исчезает. Final wire unchanged, escaped/ordinary fallback; no PSS claim.
