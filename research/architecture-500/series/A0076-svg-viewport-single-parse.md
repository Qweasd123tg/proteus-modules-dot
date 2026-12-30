# A0076: Вычислить viewport сложного SVG при единственном авторитетном разборе

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb  
**Пути:** `packages/json-render/src/catalog.rs render_svg; catalog/svg_size.rs dimensions (f445c137…)`

## Причина
Guaranteed-default input may bypass DOM, but non-default sizing parses roxmltree DOM before sending source to native renderer. Whether host repeats same cost needs actual profile.

## Минимальная работа и архитектурный срез
Investigate host-certified viewport metadata or optional auto sizing capability used by native renderer; share only exact viewport semantics.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
let viewport = validated_svg_metadata.preferred_viewport();
// negotiated host capability or old explicit dimensions path
```

## Инварианты, зона и эксперимент
Desktop/SDK widget contract approval if needed. First verify actual host parser and cost, HOLD if cheap/different. Preserve units/viewBox/default/error precedence, empty/256KiB, namespace/fragments/security/assets/no external paths, layout zoom/preview, 16–256KiB SVG+malformed, pixel and size parity.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 100 non-default128KiB SVGs under256KiB:100 Extension roxmltree full parses over12,5MiB→0 conditionally if host metadata certified. Native actual parse remains; if both really parse twice 200→100 hypothetical. Current guaranteed-default no-DOM path unchanged; HOLD until profiled.
