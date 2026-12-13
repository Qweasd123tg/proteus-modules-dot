# Дополнительная проверка лимитов и атрибуции

Это опциональный тест для **отдельной чистой копии** Proteus-core, не часть патча. Нужны Core `88258a0645cea6eb336f02556693568e65f593dc` и совместимая тестовая поставка Modules. Вызовы идут через настоящий `WorkflowHostRuntime` и `BoundTools`; инструмент, policy и транспорт ответа на согласование синтетические. Два настоящих таймера по умолчанию истекают одновременно через 30 с.

В корне временной копии Core, на каждой стороне сравнения:

```sh
proof=/absolute/path/to/this/directory
d=crates/proteus-core/src/core/workflow_host
cp "$proof/probe.rs" "$d/arch23_probe.rs"
printf '\n#[path = "arch23_probe.rs"]\nmod arch23_probe;\n' >> "$d/batch_tests.rs"
export ARCH23_TRACE="$PWD/arch23.trace"
python3 scripts/test.py -p proteus-core --lib arch23_limits_and_attribution
cmp "$proof/expected.trace" "$ARCH23_TRACE"
```

Повторить во второй чистой копии с применённым патчем. Не добавляйте `arch23_probe.rs`, импорт или `arch23.trace` в продукт. В trace 92 SHA-256 сериализованного `ToolResult`; из метаданных исключена только длительность `duration_ms`. При различиях состава Cargo features или сериализации сначала сопоставляйте две трассы в одинаковом окружении.

На исходном стенде использован не полный запуск `scripts/test.py`, а изолированный `rustc --test` с тем же добавочным модулем и ранее собранными зависимостями. Приведённый выше штатный способ для полноразмерной машины отдельно не запускался.
