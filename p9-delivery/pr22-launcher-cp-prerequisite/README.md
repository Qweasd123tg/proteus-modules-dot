# P9: требование к `cp` при запуске Portable

[Скрипт запуска Desktop](https://github.com/Proteus-harness/Proteus-desktop/blob/f6edc7231940092f83b4f99b05ed24acb20cf3d2/scripts/portable/proteus-native#L22-L39) копирует недостающие вложенные профили через `cp -R --update=none` до запуска клиента. Для GNU `cp` эта опция доступна начиная с [coreutils 9.3](https://github.com/coreutils/coreutils/blob/v9.3/NEWS). В обычном пути ошибка копирования не игнорируется.

На GNU coreutils **9.7** проверил саму команду во временном каталоге, без запуска launcher: пустой каталог заполняется, изменённый файл не перезаписывается, недостающий соседний файл добавляется, повторное копирование завершается успешно. Ошибочная цель по-прежнему даёт ненулевой статус. [Результат](result.json)

Это уточнение документации; скрипт не меняется. Не заменяем опцию вслепую на `cp -n`: некоторые версии GNU возвращают ненулевой статус при пропуске. Debian 12 поставляет [GNU coreutils 9.1](https://packages.debian.org/bookworm/coreutils) и [glibc 2.36](https://packages.debian.org/bookworm/libc6), то есть уже ниже заявленного в README минимума glibc 2.39. Это не расширяет список поддерживаемых систем и не заменяет проверку полноценной поставки.

Основа Desktop: `f6edc7231940092f83b4f99b05ed24acb20cf3d2`. Патч только для README, проверен `git apply --check`. SHA-256: `cb7a2de7065505aee2999723f9caed480e1f5f5af954dce4c529edb7dd77c9a9`.
