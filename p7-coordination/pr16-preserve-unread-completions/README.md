# P7: не терять непрочитанные результаты задач

Координатор хранит до 64 сессий и до 64 записей и непрочитанных результатов на сессию. При открытии новой задачи или сессии прежний код мог освободить место за счёт результата, который ещё никто не забрал. Теперь уже готовые результаты остаются доступны: при заполнении координатор отклоняет новый запуск до чтения, а затем переиспользует только освободившиеся места. Порядок выдачи и порция по восемь результатов не меняются. Принудительное завершение владельца, права и IPC не затронуты. Это изменение встроенного координатора, не перенос политики координации из Core.

## Применение

Основание: точное Core-дерево `5485cc12fc85f5ecce587a8a88c35e4ec6f1c700` из [пары headless-патчей](../../verification/headless-source-handoff/). Итоговое дерево `6cd5e41c7bc6c74819f589ffcea377495acef666`, SHA-256 патча `c0194e0cf3334c9fcef4dc4a9ebc17f374d1c5ab2836951e77b2af50e9c46c14`.

```sh
test "$(git write-tree)" = 5485cc12fc85f5ecce587a8a88c35e4ec6f1c700
git apply --check --index /absolute/path/to/0001-p7-protect-unread-collaboration-completions.patch
git apply --index /absolute/path/to/0001-p7-protect-unread-collaboration-completions.patch
test "$(git write-tree)" = 6cd5e41c7bc6c74819f589ffcea377495acef666
```

## Проверка

Один Linux libtest Core на точном итоговом дереве: **75/75** в `core::agent_control::`, включая два новых теста на границе 64; **7/7** в `app_server::http::tests::session_reads` с отдельным Rust-воркером. Команды: `cargo test --locked -p proteus-core --lib core::agent_control:: -- --test-threads=1` и тот же запуск с фильтром `app_server::http::tests::session_reads` и собранными бинарниками из `PROTEUS_TEST_SESSION_STORAGE_MODULE`, `PROTEUS_TEST_REFERENCE_MODULE`.

Отдельная проверка `dedicated_setters_match_addressed_request_responses` вернула `ok:false` там, где ожидалось `ok:true`. Это же воспроизвелось на точном дереве **до** патча P7 и объединения ответов настроек (`42967f3…`), при том же стенде. Она не засчитана как пройденная. Сборку Desktop/Portable и полный набор тестов не запускали. [Контрольные суммы и результаты](verification.json).
