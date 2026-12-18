# Modules: проверять возможности Session Storage отдельно от callback

Удалено ложное условие «нет возможностей модуля ⇒ нет вызовов хоста». В Session Storage `display_projection` описывает обмен данными с клиентом, а право вызывать хост по-прежнему задаёт таблица полномочий pinned Core. Тест проверяет наличие нужной возможности и отдельно сохраняет проверку, что список методов хоста пуст. Производственный код, протокол и доступ не меняются.

База Modules: `9ae7b1012a3c10993cd680f88bc8fa6b0577fadc`. Pinned Core SDK: `eaece6b06e0278aaa44325cae16d487b12a140ab`. Применение: `git apply --check modules.patch && git apply modules.patch`. #1129 не нужен.

Для проверки: `python3 package.py --profile dev --print-artifacts`, затем
`PROTEUS_TEST_MODULE_ARTIFACTS="$PWD/dist/.artifacts/dev.json" cargo test --locked -p proteus-reference-module --test independent_modules`.
Исходный тест останавливался на Session Storage. После правки все три сценария проходят на стандартной сборке и с #1129. Проверяются манифесты и каталоги всех 20 воркеров. Для обоих backend Session Storage действительно проходит запись и чтение тестовой истории, а не только проверка структуры манифеста. Это не полный прогон всего Modules.
