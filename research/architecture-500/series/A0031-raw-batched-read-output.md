# A0031: Читать несколько сырых файлов сразу в конечный выходной буфер

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c  
**Пути:** `tool/file-tools/src/read_many.rs (069b0901…)::invoke_json/read_single_raw/read_raw_prefix/read_text_prefix`

## Причина
One-file donation exists, multi-raw still reads scratch then copies into accumulating output.

## Минимальная работа и архитектурный срез
Remember append start, read bounded bytes directly into output, validate/trim only new segment and rollback invalid/error; one final string conversion.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let before = output.len();
append_raw_file(&mut output, header, limit, size_hint)?;
if invalid { output.truncate(before); }
```

## Инварианты, зона и эксперимент
Scope allowed. Preserve numbered legacy initially, headers/metadata/exact budgets, cancellation, empty/duplicate paths, UTF8 split vs interior invalidity, stale size grow/shrink. 1/2/20 files and ordinary small growth controls; allocator peaks/PSS/CPU and exact wire. Distinct from #1039 single-file donation.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 2×90 КиБ files under200 КиБ output: prior peak separate scratch92 160 B→0 separate raw scratch; removes184 320 B body append copies. Existing single-file donation excluded; max per-file100 КиБ; allocator capacity/PSS unknown.
