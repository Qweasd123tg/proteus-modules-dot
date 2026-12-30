# A0001: Выбирать только реально нужный графический драйвер

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243  
**Пути:** `src/graphics.rs; vendor/gpui-fast-wgpu/src/intel_vulkan.rs; vendor/gpui-fast-wgpu/src/wgpu_context.rs`

## Причина
BamboUI reports that selecting the compositor GPU ICD rather than all installed ICDs eliminated major driver mappings. Proteus already filters single NVIDIA and has release-only modern Intel ANV direct loading with fallback; AMD/older hasvk or multi-GPU are unverified.

## Минимальная работа и срез
Only the chosen GPU's driver and required layers need be loaded on the ordinary path. Avoid loading unrelated software and foreign adapters, not GPU functionality.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
per_child = VerifiedDisplayGpu::unique().and_then(known_manifest); // diagnostic only
run_same_synthetic_binary(per_child.or(default_loader));
// never override user VK_*/offload preferences; fallback first class
```

## Инварианты и эксперимент
Native GPU owner/vendor change requires coordination; first use external read-only inventory and per-child explicit override on identical disposable benchmark; no production change. Compare actual adapter, maps, PSS/PssAnon/RssFile, warm/cold first visible frame and present; multi-GPU, PRIME, headless, unknown, driver failure and user overrides. Companion diagnostic in fixtures/A0001.

## Уровень доказательства
BamboUI benchmark: https://bamboui.art/docs/benchmarks/vs/gpui/gpui/ — PSS 121.9→26.8 MiB in that project's own test; not a Proteus measurement.

[Диагностика и скрипт](../fixtures/A0001/README.md) — проверен синтаксис, GPU не измерялся.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Внешний A/B BamboUI, тот же их сценарий: PSS 121,9→26,8 МиБ (−95,1 МиБ, −78%), анонимная 28,5→10,4 МиБ, вход в render 126,6→35,5 мс. **Не Proteus**; современный Intel/NVIDIA уже частично покрыты, возможный профит на нашем железе 0 до сопоставимого A/B.
