# A0068: Выбранный навык без удержания всех метаданных каталога

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c  
**Пути:** `tool/skill-pack/src/discovery.rs (16868094…); lib.rs (420c503f…) discover_skills/discover_from_roots/insert_root/invoke_skill`

## Причина
Selected lookup parses/retains entire catalog, formats discarded warnings, sorts Vec then find(id && enabled).

## Минимальная работа и архитектурный срез
Policy accumulator keeps all identities/paths/precedence/count for validation but full doc only selected; no early scan exit.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
enum Admission { Catalog(Vec<Doc>), Selection { wanted:Id, chosen:Option<Doc>, identities:Index } }
observe_every_valid_or_error(doc);
```

## Инварианты, зона и эксперимент
Scope allowed. Full validation and fatal malformed unrelated user/project document/error order, plugin cap, canonical first/tie/duplicate, disabled override. 128 near-max descriptions, all duplicate combinations, exact selected reply/warnings semantics, allocations/PSS/sorts; no large app claim.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 128 valid skills,127 unselected descriptions1024 four-byte scalars:520192 B (~508KiB) retained decoded description bytes→0 beyond selected + one-doc transient. IDs/precedence/count and all validation/reads remain; normal small lower.
