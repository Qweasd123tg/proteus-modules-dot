# A0046: Ранжировать автодополнение до создания тяжёлых действий

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** TUI ce0fb189766649bf7780018b6e11c98e517b1fb9  
**Пути:** `packages/cli-rs/crates/tui/src/prompt/autocomplete/mod.rs:590,718–770,1205–1315`

## Причина
Every query builds full Item including JSON per skill/agent/reference, strings and padding before ranking and selecting top20.

## Минимальная работа и архитектурный срез
Rank borrowed/light candidate descriptors, materialize chosen opaque action only for admitted menu entries; empty query semantics preserved.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
struct Candidate<'a>{ label:Cow<'a,str>, kind:CandidateKind<'a> }
let picked = rank(&candidates); materialize_selected(picked);
```

## Инварианты, зона и эксперимент
Preserve full-menu padding width, file priorities/recent/history/queueability, exact action/value and Unicode. 20k skills/references/commands and20 keystrokes; JSON objects/CPU/alloc/PSS and native menu/small controls.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 20k local candidates×20 nonempty queries with≥10 winners: 400 000 owned Item/JSON constructions→200 (actual ROWS10). Ranking visits remain400k; empty full list unchanged, command-only lacks JSON.
