# A0034: Не держать всё заведомо неверное описание навыка

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c  
**Пути:** `tool/skill-pack/src/discovery.rs (16868094…) read_skill_metadata/split_frontmatter/read_utf8_tail`

## Причина
Omit body normally streaming; definitively missing first marker or malformed header can fall back to full bounded file retention just to validate errors.

## Минимальная работа и архитектурный срез
State machine for opening marker then streaming drain+UTF8/size validation without keeping irrelevant body on proven invalid opening. Missing closing marker more complex; legacy fallback until same bytes guaranteed.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
if opening_definitively_invalid { drain_validate_exactly(reader)?; return same_frontmatter_error(); }
```

## Инварианты, зона и эксперимент
Scope allowed. Preserve UTF8/overflow/EOF precedence and warnings, malformed prefixes, CRLF, missing marker, long line; no two-read mutation ambiguity. Malformed peak and valid catalog controls. Research only.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 256KiB valid UTF8 file with provably invalid opening marker: retained raw262 144→≈8192+3 B chunk/carry (+marker), ~248 КиБ nominal reduction. All bytes still read; huge/missing closing marker unresolved; healthy unchanged.
