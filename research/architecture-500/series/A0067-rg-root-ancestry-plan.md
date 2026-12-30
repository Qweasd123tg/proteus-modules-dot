# A0067: Не проверять общих предков отсутствующих каталогов повторно

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c  
**Пути:** `context_provider/rg-search/src/lib.rs search_roots/build_rg_command (0a44fbac…)`

## Причина
For each prefix, resolve nearest existing directory with repeated stat shared ancestors before BTreeSet dedup.

## Минимальная работа и архитектурный срез
Lexical candidate plan and per-invocation ancestry memo only if stable directory scenario proven; retain individual required probes otherwise.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
fn resolve(p: Path) { let trail = missing_ancestors_until_known(p); remember_only_proven_stable(trail); }
```

## Инварианты, зона и эксперимент
Shared provider scope approval. Preserve dot coverage/order/duplicate/symlink/permissions/normalization and races in mutable workspace; do not weaken postfilter/containment. Missing sibling and changing filesystem fixtures, stat count and exact command/output. HOLD if memo masks source mutation.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.
