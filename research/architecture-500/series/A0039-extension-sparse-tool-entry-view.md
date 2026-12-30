# A0039: Разреженное представление инструментальных строк по абсолютному индексу

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb; Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `Desktop src/declarative/session.rs::ToolEntry::project; Extensions sdk/src/host.rs session_update entries; plan/model.rs::CurrentTool::find`

## Причина
Irrelevant rows become dense nulls solely preserving absolute splice positions; Vec<Value> stores/splices and plan scans skips nulls.

## Минимальная работа и архитектурный срез
Opt-in sparse runs with logical length and absolute `(index,row)`. Preserve only meaningful rows and original ordering; legacy dense unchanged.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
struct SparseEntries { logical_len:usize, interesting:BTreeMap<usize,Entry> }
splice_logical(start, removed, inserted_len, rows);
```

## Инварианты, зона и эксперимент
SDK/contract owner approval. Preserve user/tool boundaries, duplicate/latest IDs, draft status, original epochs and truncation/splice, no fabricated markers. 50k/125k rows with 100/1000 relevant rows, exact dense oracle at each event; wire/CPU/RAM.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 50k rows/100 relevant:49 900 null placeholders (~5B incl comma)=249 500B eliminated before sparse index overhead, scans50k→100 interesting. 125k/1k≈620k B placeholders,125k→1k visits. Value size/PSS unknown.
