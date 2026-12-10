# Совместная проверка восьми правок виджета Model

Чистые исходники Proteus-desktop-extensions: `35aa975ae63bb1ff26965671550e1d261833e2eb`, SDK tree `8e9ad2649c8f9bef2723f8e29ae465a22f727c46`, выбран Desktop `5ca9b96b2cd65e94bed5ccda3d6b9f12a5913448`. Патчи взяты из опубликованного Dot `5951cccec30e535ef4708e3d9d3568aaa340ed65`. Две изолированные копии созданы через `git archive`; в одной последовательно прошли `git apply --check` и `git apply` на каждом шаге:

1. [#0883](../ready/0883-extensions-narrow-legacy-model-picker.patch)
2. [#0884](../ready/0884-extensions-match-model-effort-by-provider-and-name.patch)
3. [#0890](../ready/0890-extensions-store-preview-model-selection-once.patch)
4. [#0900](../ready/0900-extensions-validate-model-popup-actions-without-render-projection.patch)
5. [#0906](../ready/0906-extensions-build-preview-badge-face-only-when-supported.patch)
6. [#0908](../ready/0908-extensions-resolve-model-selection-from-two-values.patch)
7. [#0916](../ready/0916-extensions-share-model-catalog-warnings.patch)
8. [Вариант #0951 после #0890](../diagnostics/w200-effort-index-after-0890.patch) **вместо** файла #0951 из ready/.

Не меняйте порядок #0883 и #0916: предупреждение каталога затрагивает контекст более раннего патча. Это проверка полного перечисленного стека, не всех возможных его подмножеств.

Заново собрал SDK с HTTP и Model с каждой стороны, Linux x86_64, rustc 1.95.0, `-D warnings`, с прежними совместимыми зависимостями. Штатные результаты: **109/109 SDK и 30/30 Model на каждой стороне**. Независимые протокольные сравнения полных кадров двух реальных процессов: 442 сценария действий степпера / 1 350 одинаковых кадров (24 живых записи, ни одной из 26 демо-панелей не записывала сессию), 384 сценария каталога / 960 одинаковых кадров (128 раскрывающихся предупреждений).
- SHA-256 effort: `f8a825f6ab4ed9238d108ea5f9f085b8520a798583444dc9a8d7b3f495c2c7c9`.
- SHA-256 каталога: `1689dcf546effeb5dd15283024cf54806dc4d3baa8755d9c40d99204fa22b070`.

Не запускал графическое окно, реальный провайдер или Portable. Автоматическая запись запасного уровня при отрисовке бейджа не менялась. Номера и счётчик не меняются: это проверка сочетания уже опубликованных правок.
