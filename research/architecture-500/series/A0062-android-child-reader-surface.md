# A0062: Вложенный просмотрщик не должен создавать полноценный корневой Chat

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Android 11f74d3392d860ec3059b56e142a620bb7694d55  
**Пути:** `gpui-lab/src/ui/child.rs:73–109; ui/mod.rs:205–317 Chat construction`

## Причина
Each depth≤16 child uses full Chat: root draft/submission/model/session/folder/pairing state, focus/scroll handles and font enumeration, mostly unnecessary reader state.

## Минимальная работа и архитектурный срез
Extract narrow ChatSurface transcript/interaction/appearance/reader and RootController for root-only functions; share immutable appearance/catalog, independent reader visit/anchor/cancel.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
struct ChatSurface { transcript:Transcript, interaction:ReadInteraction, appearance:Arc<Appearance>, reader:Reader }
struct RootController { surface:ChatSurface, composer:RootOnlyState }
```

## Инварианты, зона и эксперимент
Preserve stack/history/Back, selection, root IME/resume, parent reconnect, child authority/cancel isolation. 1/4/16 reader layers and5k pages, PSS/init latency/root one startup controls. No protocol changes.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Depth16:17 full Chat constructors→1 root+16 narrow; font enumeration17→1 if immutable share proved,16 duplicate root-only handle/state groups avoided. Many fields empty so exact PSS unknown; lone root unchanged.
