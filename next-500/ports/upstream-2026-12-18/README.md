# Совместимость серии с обновлением upstream 18 декабря

Оригинальные патчи в [реестре](../../STATUS.md) и их закреплённые базы не менялись. Ниже поправки для свежих баз, они не входят в счётчик. Накладывайте на чистые копии (не на рабочее дерево с локальными изменениями), с проверкой `git apply --check --index --whitespace=error` перед `git apply --index --whitespace=error`.

| Компонент | Свежая база | Результат |
|---|---|---|
| Core | `ff5e7a387717cb2b5a049bd44de77ab78d4f89f8` | Все 21 по порядку применяются и точно откатываются. Дерево после: `d291721b792e04f5c5fa40a429c33699cfd97b42`. Сборка не запускалась. |
| Modules | `4c45c14a3902b647eb123a208bff4cc26c20a709` | Все 22 по порядку применяются и точно откатываются. Дерево после: `db921fa24e847ecc62aa0d7b6e47b160715338e6`. Проверка locked-зависимостей и 39 тестов упаковки/каталога прошли; не полная сборка. |
| Desktop | `831f978d8037c5c6344200cfad7ad8d21326cef0` | Нужна поправка **после** всей серии: без неё новый путь истории обращается к функции, которую #104 переименовал. |
| Extensions | `56163b8f316c30f11667f2adc2ed85d71d082a31` | Нужно заменить #24 и **пропустить #94**: он применяется, но отменяет новую сортировку версий в списке моделей. |

## Desktop

Примените эти 21 патч по порядку и затем [поправку для нового Desktop](desktop-831f978d-after-series.patch):

```text
0001-desktop-diff-count-during-parse.patch
0006-desktop-window-checkpoint-indexed-membership.patch
0016-desktop-share-unbound-tab-checkpoints.patch
0017-desktop-stream-release-source-status.patch
0028-desktop-reuse-reconnect-revision.patch
0029-desktop-bounded-legacy-launcher.patch
0035-desktop-release-worker-owner-membership.patch
0042-desktop-stream-license-source.patch
0051-desktop-share-terminal-toolchain-staging.patch
0058-desktop-share-codex-catalog-winners.patch
0068-desktop-skip-hidden-tail-display-edits.patch
0074-desktop-plan-terminal-input-without-unused-encoding.patch
0084-desktop-classify-live-server-origin-at-snapshot.patch
0090-desktop-borrow-values-in-approval-preview.patch
0096-desktop-update-session-marks-in-one-map-entry.patch
0099-desktop-evict-closed-tabs-without-shifting-history.patch
0104-desktop-combine-mobile-detail-projection-pass.patch
0110-desktop-unify-widget-key-validation.patch
0116-desktop-skip-second-diff-clipboard-scan-for-one-gap.patch
0120-desktop-rank-fallback-pane-in-one-scan.patch
0125-desktop-share-pane-extent-without-staging-array.patch
desktop-831f978d-after-series.patch
```

Итоговый `git write-tree`: `167c2dc56d935ee86259573072a10fac538729b2`. С поправкой полная серия точно откатывается. 72 000 изолированных сравнений подгрузки истории совпали, включая расчёт завершённости на каждой строке. Полный GPUI не собирался.

## Extensions

Примените перечисленные 20 файлов по порядку. Для #24 используйте [замену](extensions-56163b8-replace-0024.patch) из этой папки вместо исторического #24. Исторический #94 не применять, даже если `git apply --check` его принимает.

```text
0002-markdown-scan-footnotes-only-in-tail.patch
0007-sdk-route-publication-one-read.patch
0012-files-batch-vanished-subtrees.patch
0022-git-section-paths-one-pass.patch
extensions-56163b8-replace-0024.patch
0033-sdk-own-prepared-url.patch
0036-model-picker-cache-sort-rank.patch
0043-context-grid-donor-heap.patch
0047-extensions-plan-borrow-popup-rows.patch
0056-extensions-shared-worker-frame.patch
0060-extensions-single-inbox-wait.patch
0064-extensions-one-ordered-view-route-owner.patch
0069-extensions-stream-cargo-package-output.patch
0078-extensions-share-json-byte-budget.patch
0081-extensions-wrap-named-tab-after-child-validation.patch
0087-extensions-share-file-rename-destinations.patch
0101-extensions-project-context-report-once.patch
0112-extensions-reuse-git-patch-byte-accounting.patch
0123-extensions-reuse-path-suffix-for-folded-folder-labels.patch
0128-extensions-share-model-effort-selection-projection.patch
```

Итоговый `git write-tree`: `fd8c29a4eb0db05fe7ae4d9bfb4c810d8ceb841c`. Полный откат проверен. 57 нативных тестов Model и 1 процессный тест прошли. Причину #94 воспроизвёл локальным процессом: свежая версия отдаёт 6.3 → 6.2 → 6.1, с историческим #94 порядок становится 6.1 → 6.3 → 6.2. Полное приложение не собиралось.
