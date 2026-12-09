# Опубликованный #0313: две дополнительные штатные границы каталога

Dot `2147e9035e9c941848d2f1339ad48fe4ea9a5400`, `coupling/ready/0313-core-defer-discardable-active-catalog-fallback.patch`: raw blob `bec55e05aed121de855dbf84d97c80a86eaa04e3`, 2696 Б, SHA-256 `89056762e1ea63558a4a5efecb6e2850be0694545eeae8cb6a41e45119f3172f`. Побайтно совпадает со штатно проверенным Wave68 кандидатом, строгая обратная проверка прошла. Core+30 `27701414428527ea5996d2b1f8a8b3d06cf954d6`, неизменный Cargo.lock Git `f838a4ce2a2b5044ec95d17f51b105d93b604f19`, ELF `c416970e5053b666c0f741a03bf1c595ee92c471be1c5a44ec099909e56554cb`.

| Штатный тест, не повторявшийся с Wave68 | Итог |
|---|---:|
| `module_session_option_is_validated_scoped_and_restored`: при смене провайдера во время приостановленного Cached ответа предыдущий снимок остаётся согласован со своим провайдером и настройки восстанавливаются | 1/1, 0,38 с |
| `picker_discovers_both_routes_and_switches_an_identical_model_id`: каталог сохраняет одинаковый ID в двух разных маршрутах, выбор по строке остаётся локален к маршруту, явный выбор переживает повторное открытие | 1/1, 0,33 с |

Оба используют локальные Python/storage фикстуры и временные профили; инференс, внешние HTTP/провайдеры и полный suite не запускались. Core не пересобирался, файлы не удалялись и checkout не менялся. Доказательство относится к корректности отображения, конкурентности и сохранения, не к замеру ускорения.

Контрольные суммы:
89056762e1ea63558a4a5efecb6e2850be0694545eeae8cb6a41e45119f3172f  published-0313.patch
ea88f4421d41e7db392a10cda2cd38c6adc02ee4ddf979ad65523ea4f13cb0ac  fixture-verification.log
c17729ec53e31b8517f53ccea2c52629e150825fd49c347566a676df57428c12  module_session_option_is_validated_scoped_and_restored.log
3db2dbd021e2ad5f330dede9e58b760eaae8135b27c6e727114738857be325cb  picker_discovers_both_routes_and_switches_an_identical_model_id.log
8b5567fca21621106efed1d75957ac062d2ffb37ec426625be9a35298c8277f8  status.log
