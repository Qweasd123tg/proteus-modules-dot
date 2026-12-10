# W189 · упрощение без изменений контрактов

- [#0883 Список моделей без зависимости от всего Host](../ready/0883-extensions-narrow-legacy-model-picker.patch): [30/30, 512 идентичных кадров](wave189-narrow-legacy-model-picker.md).
- [#0884 Поиск уровня: только точная пара провайдер/модель](../ready/0884-extensions-match-model-effort-by-provider-and-name.patch): [30/30; 150 кадров без изменений](wave189-model-owner.md).
- [#0885 Одно правило для запроса и ответа в контексте](../ready/0885-core-share-root-model-exchange-check.patch): [4/4; 2 916 комбинаций](wave189-core.md).
- [#0886 Один путь активации вкладки предпросмотра](../ready/0886-desktop-use-one-path-to-activate-preview-replacement.patch): [83/83; 1 280 снимков совпали](wave189-desktop.md).
- [#0887 Один словарь имён между Portable и релизом](../ready/0887-desktop-share-pinned-component-names.patch): [154/154; 74 сценария](wave189-build.md).
- [#0888 Убрать дублирование пути сессии в кэше виджета](../ready/0888-extensions-remove-session-path-from-context-popup-cache.patch): [10/10; 26 кадров и одинаковые GET](wave189-context.md).
- [#0889 Кэш OpenCode Go больше не хранит сырой формат лимитов и модальностей](../ready/0889-modules-keep-normalized-opencode-go-catalog-fields.patch): [4/4; 149 каталогов и 500 комбинаций](wave189-modules.md).

Патчи проверены по отдельным входам и закреплённым исходникам, не полной сборкой приложения. Перенос fallback уровня из виджета не сделан: он изменил бы поведение клиентов без GUI. Подробности в отчёте #0884.
