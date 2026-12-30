# A0069: Валидировать неиспользуемые YAML поля без материализации значений

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c  
**Пути:** `tool/skill-pack/src/discovery.rs SkillFrontmatter (_metadata Option<BTreeMap<String,String>>, _license, _allowed_tools)`

## Причина
Owned fields exist solely for type validation, unused downstream; large metadata allocates map and strings.

## Минимальная работа и архитектурный срез
Validation-only typed visitors consume each exact serde_yaml string/pair without retaining full map; never use IgnoredAny.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
struct ValidationOnlyString; struct ValidationOnlyStringMap;
// Deserialize visitor must match pinned old type semantics/error exactly
```

## Инварианты, зона и эксперимент
Scope allowed. Pinned serde_yaml exact null/unit/tag/alias/numeric/bool coercion, duplicate keys, source location and error text; if any mismatch keep old. 256KiB metadata-heavy header, escaped/unquoted malformed aliases/dupes; alloc peak/CPU and old parse oracle.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Valid header10k unique8B keys+8B vals (~210k ASCII source):160 000B map key/value payload+20k string owners→≤16B pair scratch (or borrow), no retained BTreeMap; parser temporaries/error equivalence unknown, not PSS.
