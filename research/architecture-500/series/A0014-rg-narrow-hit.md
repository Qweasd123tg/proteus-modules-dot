# A0014: Не создавать ContextChunk там, где нужен только поисковый результат

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c  
**Пути:** `context_provider/rg-search/src/lib.rs::build_rg_match; context_provider/rg-search/src/tool.rs::encode_workspace_reply`

## Причина
One rg match becomes full ContextChunk with source string, PathBuf, content, JSON metadata line; tool serializes these exact fields immediately. Provider needs actual ContextChunk, tool reply can consume smaller internal type.

## Минимальная работа и срез
Generic private collector uses minimal SearchHit and projects into provider format only at provider boundary.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
struct SearchHit { path:String, content:String, line:u64 }
fn emit(hit: SearchHit, sink: &mut impl HitSink) { sink.accept(hit); }
// provider sink maps to exact ContextChunk, tool sink serializes existing output
```

## Инварианты и эксперимент
Physical path context_provider/rg-search crosses ambiguity of authorized tool-only zone: get approval before shared code edits. Preserve exact JSON ordering/metadata+output, UTF8, path filters, errors/cancellation, truncated lines. Matched 1/20/1000/10000 hits; bytes/allocations/CPU and byte parity.

## Уровень доказательства
Source evidence only. Public contracts and duplicated externally visible fields unchanged.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 10k accepted rg matches: 10k source 'rg' + 10k metadata 'line' keys/map construction→0 промежуточных;70 000 B (68,36 КиБ) буквальных owned строк + backing неизвестно. 20k tiny allocations conditionally removed; default20 лишь140 B, public JSON identical.
