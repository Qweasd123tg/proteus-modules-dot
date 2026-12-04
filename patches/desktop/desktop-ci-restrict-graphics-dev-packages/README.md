# Release verify: графические зависимости только в задании Desktop

Задания проверки Core и Modules запускают свои штатные Cargo/SDK проверки; существующие независимые workflow на тех же Ubuntu 24.04 уже выполняют их с общим списком. Графические заголовки не найдены в точных lockfile и просмотренных офлайн Cargo build-графах. Список зависимостей Desktop и Extensions не меняется; финальная упаковка, smoke, проверка исходников и публикация не тронуты.

12 пар прогонов точного Bash-блока с заглушкой APT для четырёх секций и успешного/ошибочного исхода: Core / Modules каждый запрашивает 7 пакетов вместо 20; Desktop по-прежнему 20, Extensions 7. Порядок команд и fail-fast сохранены. Проверены графы Core full (293 units), Modules full (421) и conformance (142); standalone starter проверен по lockfile, не собран. Реальный hosted CI и время установки не измерялись.

Применение: git am 0001-desktop-ci-restrict-graphics-dev-packages.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: 061f6e2bc7bed394116cfa6934a080dca804233f
Дерево: 5f0e6e2c6489afcee8223c409c59ecd2d01494f5
Компонент комплекта: desktop
