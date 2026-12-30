# A0063: Компактное владение каталогом моделей и вариантов

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Android 11f74d3392d860ec3059b56e142a620bb7694d55  
**Пути:** `gpui-lab/src/remote.rs:983–1055 options decode; session.rs:1474+ Vec<Setting>`

## Причина
Decode allocates strings per Choice then cold picker retains many provider/name/value/description allocations.

## Минимальная работа и архитектурный срез
Private string arena + offsets + optional bits with repeated provider interning within budget, borrowed choice view. Keep ordinary small vec.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
struct ChoiceCatalog { strings:String, rows:Vec<ChoiceDescriptor> }
fn view(&self, row:usize) -> ChoiceView<'_> { self.rows[row].resolve(&self.strings) }
```

## Инварианты, зона и эксперимент
No duplicate raw representation/public wire. Exact UTF8/escaped/empty/duplicates/order, description comparison, selected first match, revision fencing. 8/256/4096 options, Unicode, open/closed picker; allocations/PSS/decode/first layout and action/query latency.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 4096 choices ×4 Strings (assumed 64bit24B owner)384KiB→160KiB at proposed40B descriptors, −224KiB. Labels avg24B/16 unique98 304→384 B, another~95,6KiB; optimistic ~319,6KiB nominal, excludes arena growth/index and temporary decode. Small8 old path.
