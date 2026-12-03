# SDK Analytics: список сессий и заголовок за один проход

Выбранный заголовок больше не ищется отдельным обходом каталога.
Один проход готовит пункты и при первом совпадении сохраняет подпись
выбранного пункта. Порядок, реакция на дубли и отсутствующий выбор,
состояние просмотра, HTTP и публичный контракт SDK прежние.

На 2500 сессиях с выбором в конце: медиана сборки списка 4,89 → 4,12 мс.
На 10000: 19,59 → 16,79 мс. Выбор первой сессии почти не изменился.
Девять JSON-кадров побайтно совпали. Штатные Cargo-тесты SDK, Analysis
и Usage прошли, включая doctest. Это замер построения списка,
а не общей задержки продукта или PSS.

Результаты наборов: test result: ok. 19 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.04s test result: ok. 20 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.02s test result: ok. 97 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.44s test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s 

Применение в исходном репозитории: git am 0001-analytics-session-picker-one-pass.patch
База: c490d8b4970525629c0626465de7f58468cc51fd
Коммит: f86d4fccca797bbd54bf6e2b80e6f3bafc6266a6
Дерево: 6b2149da668acc76865bbb46076f0e60dcb1dcc3
