# A0033: Не собирать промежуточный stdout+stderr перед ответом

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c  
**Пути:** `tool/git-tools/src/lib.rs (c7b295a1…) read_limited/finish_git_result/render_git_output/owned_lossy_output`

## Причина
Capture retains both strings, then joins output allocating/copying, then escapes JSON.

## Минимальная работа и архитектурный срез
Serialize separate borrowed lossy fragments directly into exact output field, inserting one separator; preserve separate UTF8 decoder semantics.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
wire.output(|out| { out.escape(stdout_lossy); if needs_separator {out.escape("\n");} out.escape(stderr_lossy); });
```

## Инварианты, зона и эксперимент
Scope allowed. Invalid/truncated UTF8 across streams must not merge decoder state. Exact field ordering, empty success, errors/output caps/exit/timeouts, 2×200KiB dense escapes and small controls; allocator/PSS/CPU. Max intermediate bounded; no app-wide claim.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 200 КиБ stdout+200 КиБ stderr capture409 600 B stays. Separate encoding removes 204 800 B stderr append+LF copy/reallocation/intermediate combined buffer; no guaranteed PSS reduction because raw and final still live.
