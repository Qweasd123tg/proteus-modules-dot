# A0066: Компилировать буквальные пути один раз на запрос

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c  
**Пути:** `context_provider/rg-search/src/lib.rs:read_rg_matches/search_path_matches (0a44fbac…)`

## Причина
Per-search file cache covers same file but each distinct file still invokes full predicate scans for qualifying paths.

## Минимальная работа и архитектурный срез
Compile exact normalized literal starts/ends matcher once only after pinned contract semantics proven; preserve original predicate fallback.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
struct PathPlan { prefix:Matcher, reversed_suffix:Matcher }
fn matches(&self,p:&str)->bool { self.prefix.matches(p) && self.reversed_suffix.matches(p) }
```

## Инварианты, зона и эксперимент
Shared rg provider path approval. Inspect pinned contract normalization; empty lists/literals wildcard/duplicate, slash/backslash, Unicode, overlaps. 0/1/8/100/1000 filters × distinct files and same-file, rg output exact, CPU/allocation. HOLD if not literal equivalent.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 1000 disjoint normalized prefixes ×1000 distinct paths matching final prefix:1M full predicate evaluations→≤11k binary-search key comparisons after sort (not equivalent CPU cycles). Same-file cached runs and <8 ordinary path unchanged; pinned literal matcher semantics verified, equivalence required.
