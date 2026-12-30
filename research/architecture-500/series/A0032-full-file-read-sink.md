# A0032: Чтение всего файла и подсчёт строк в одной стадии

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c  
**Пути:** `tool/file-tools/src/read.rs (6599482d…) FullReadCheck::read/read_full_cancellable/complete_file_line_count/read_result`

## Причина
Default full read accumulates Vec, validates String, separately scans all LF then serializes.

## Минимальная работа и архитектурный срез
Track newline count and last byte on each admitted read chunk, optionally combine UTF8/JSON sink later only if error precedence preserved.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
sink.bytes.extend_from_slice(chunk);
sink.lf += chunk.iter().filter(|&&b| b == b'\n').count();
// emit exact metadata only after EOF, overflow and cancellation checks
```

## Инварианты, зона и эксперимент
Scope allowed. No early invalid UTF8 error if overflow/I/O/cancel should win. 63/64KiB chunks, 2MiB/+1, CRLF/no final LF, UTF8/control errors, exact metadata/wire. Phase CPU/read/PSS; stronger encoded sink separate later.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Valid2MiB file separate LF traversal2 097 152 B→0 separate pass if counted while reading; counts still performed. Stronger streaming JSON sink 2MiB raw+final→64KiB scratch+final =−1,9375 МиБ intermediate conditional, exact EOF/error/metadata fallback.
