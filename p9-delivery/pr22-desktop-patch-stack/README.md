# P9: совместная проверка четырёх патчей Desktop

Проверил на одной чистой копии Desktop `f6edc7231940092f83b4f99b05ed24acb20cf3d2`. Патчи не дублируются: это упаковка готовой папки Portable, проверка целочисленной версии протокола, документация о `cp` и отдельная упаковка архива исходников.

| Порядок | Патч | SHA‑256 |
| ---: | --- | --- |
| 1 | [Упаковка готовой папки Portable](../pr22-deterministic-portable-envelope/0001-deterministic-portable-envelope.patch) | `e443dd6b37c14e6405e5853d3349f13eee09afe3797462b2009f06ad1cf8f30d` |
| 2 | [Тип версии протокола](../pr20-protocol-type-parity/0001-align-portable-protocol-type.patch) | `98951ec45828c9f16c56cca4459cf3de1d6c715e9eee7c9c1c64bc6355722983` |
| 3 | [Требование к `cp`](../pr22-launcher-cp-prerequisite/0001-document-portable-cp-prerequisite.patch) | `cb7a2de7065505aee2999723f9caed480e1f5f5af954dce4c529edb7dd77c9a9` |
| 4 | [Архив исходников](../pr22-deterministic-source-tar/0001-deterministic-source-archive.patch) | `8c49ba755c72248aade7cadad77137a528d5d2c8184bf8dd6f04a1a3ee42873e` |

Дерево после применения: `8e86bc99f72b47e35801118429c31ef39b4bb3b9`. Тронуты README и восемь файлов Python. Обратное применение восстановило точное исходное дерево `7c8ee24f1a21ff5a44827de44ab39eeb0e6c4e02`; рабочая копия чистая.

```sh
git apply --index "$ENVELOPE_PATCH" "$PROTOCOL_PATCH" "$CP_DOC_PATCH" "$SOURCE_TAR_PATCH"
git diff --cached --check
cd scripts
python3 -B -m unittest -q test_release test_portable_serialization \
  test_release_portable_compatibility test_release_runtime_paths
```

**102 теста прошли.** Использовались временные каталоги, тестовые конфиги и подставные сборщики. Это не сборка приложения, не установка и не выпуск. Упаковку debug-символов не меняли. На текущем стенде полный сценарий сборки с настройками Desktop по умолчанию требует подготовленного Zig 0.17.0 и зависимостей терминала; на стенде они не найдены. Пытаться скачивать или запускать полный сборочный сценарий в этой проверке не требовалось.
