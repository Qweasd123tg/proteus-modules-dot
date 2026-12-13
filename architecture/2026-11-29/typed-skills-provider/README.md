# Modules: провайдер skills использует типизированный путь

Применять после [#1050](https://github.com/Qweasd123tg/proteus-modules-dot/pull/1050)
к Modules `b476a8cca8f0906455753014622d8fbdc08e7899` с обновлённым Core Contracts.
[Стек #1049 + #1050 + #1051](https://github.com/Qweasd123tg/proteus-modules-dot/pull/1051) тоже проверен.
Проверка и применение: `git apply --check --whitespace=error modules.patch && git apply modules.patch`.

Worker передаёт `ProcessContextProviderRequest` провайдеру `skills` напрямую и получает `Vec<ContextChunk>`. Внутри исчезают две записи и два разбора JSON. Прежний `provide_json` оставлен для старых потребителей исходного Rust API. JSON-RPC, идентификатор, фильтр выключенных навыков, score, XML и ошибки те же. Отдельные `catalog` и вызов инструмента `skill` не менялись. Никаких количественных заявлений об ускорении.

На старом и обновлённом поставляемых `proteus-skill-pack-module` все восемь ответов совпали побайтно. Включены старт, вывод контекста с Unicode/XML, все навыки выключены, неверный ID, неверный тип, отдельный каталог, чтение разрешённого и отклонение выключенного навыка. Фикстура использует синтетические skill-файлы и изолированный `PROTEUS_HOME`: `python3 ipc_compare.py /path/to/old /path/to/new`.
