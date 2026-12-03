# Desktop: список тем сортирует только выбранный режим

Сначала оставляем светлые или тёмные темы, затем вычисляем ключ сортировки один раз на тему. Вывод сохраняет порядок из ThemeRegistry, стабильность равных ключей и принудительное первое место fallback. Никаких правок палитры, шрифтов, пользовательских тем или формата конфигурации.

Нативный тест `appearance_picker_keeps_registry_order_and_default_with_case_ties` на настоящем registry, его встроенных темах и Unicode-коллизиях прошёл через `cargo test --offline --locked -p proteus-native --bin proteus-native appearance_picker_keeps_registry_order_and_default_with_case_ties`. Парный Rust probe дал 544 одинаковых списка. На 19 встроенных темах построение двух списков вызвало 419→28 выделений/перевыделений, 6 820→1 796 выделенных байт. Это стоимость построения списка, не ОЗУ приложения. Окно и Portable не запускались.

Применение: git am 0001-desktop-sort-only-requested-theme-appearance.patch
База: 648b2d4302348d20391fc6072a9837e1546f64f8
Коммит: ec8131babb610e8dc3841deddb7decdbb3c5a29e
Дерево: 2d1289d45b4ef80bc64c64e755b3e7b51a8676f2
