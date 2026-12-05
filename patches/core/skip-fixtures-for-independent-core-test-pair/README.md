# Пара cli_dispatch и model_process без сборки посторонних модулей


База: Core `339d1582ac9b197b5c83e000545daf628b0e1bef`; также проверено применение к очереди из 89 активных патчей B155. Применение: `git apply --check skip-independent-pair.patch`, затем `git apply skip-independent-pair.patch` из корня Core.

`python3 scripts/test.py -p proteus-core --test=cli_dispatch --test=model_process` теперь сразу запускает один `cargo test`. Первый тест использует CLI, который уже собирает Cargo, второй использует свой Python-модуль. Оба не используют независимые Storage/Reference fixtures. Раньше такой вызов с `--test=<имя>` готовил все модули и отдельно собирал Reference. При записи `--test <имя>` раньше готовился Storage, затем Reference. Широкие или неоднозначные наборы, повторение имён и заданные явно fixtures по-прежнему идут старым путём.

Проверки: 23/23 теста выбора режима и 54 парных запуска реальной точки входа с инертными дочерними командами. Покрыты `--examples`, `--bins`, `--all-targets`, второй пакет, `full`, дубли, несовпадающие имена, оба написания `--test`, четыре явных fixture override и ошибка неверного пути к явно заданному Reference fixture. Аргументы и коды возврата конечной команды (0/37) совпали. Только доказанная пара без override: три дочерних команды → одна. `receipt.json` содержит каждую пару трасс. Rust-сборка и измерение её времени не выполнялись.

Применение: git am 0001-skip-fixtures-for-independent-core-test-pair.patch
База: 339d1582ac9b197b5c83e000545daf628b0e1bef
Коммит: 492bc14feb8e4c025a0604f8cce6cb07ec757601
Дерево: 8ccde0fc553cf16fb00c377c4f96966ae52184c0
Компонент комплекта: core
