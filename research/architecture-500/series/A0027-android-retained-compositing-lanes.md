# A0027: Стабильные сущности области ввода, заголовка и истории

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Android 11f74d3392d860ec3059b56e142a620bb7694d55  
**Пути:** `gpui-lab/src/ui/mod.rs:656–797 Chat render`

## Причина
Root builds header/transcript/composer around broad cx.notify from editor, receipt or watch.

## Минимальная работа и архитектурный срез
Retain child surfaces with narrow data/commands and revision dependencies; separate scroll and editing lanes from layout-affecting root geometry.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
struct SurfaceEpochs { chrome:u64, transcript:u64, composer:u64, layout:u64 }
notify(surface_dependencies(change));
```

## Инварианты, зона и эксперимент
No shared mutable session authority or editor rewrite. Actual native GPUI pin, width/IME/safe-area/selection/appearance/theme changes broad where needed. Typing in huge archive and scrolling stable draft, mounted views/layout/frame CPU, exact focus/actions and screen parity.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 120 typing notifications with unchanged geometry/chrome: up to360 component-build entries (3 surfaces)→120 composer-only;240 fewer. Broad layout/IME changes unchanged, actual mount/layout cost unknown.
