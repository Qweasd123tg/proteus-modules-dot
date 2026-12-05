# Тесты vendor-крейтов: не проверять действующую ссылку дважды

Desktop 96a2f0cd43d85a1d9b368acd0992e7ebd1861cac, scripts/test_vendor.py. При подготовке приватной проекции для Cargo первый цикл убирает устаревшие ссылки, второй сверяет каждый действующий путь и его назначение. В первом цикле сначала проверяем, отсутствует ли имя в наборе исходных входов. Тип действующего пути и точная цель по-прежнему проверяются во втором цикле. Нет нового кеша, изменения манифеста или пропуска тестов. Это не ускорение самого компилятора.

Проверка на Linux/Python 3.12.16: четыре настоящих набора имён и видов объектов из Git (ghostty-vt, gpui-base, gpui-component, gpui-fast-wgpu), воспроизведены во временных каталогах с инертным содержимым. 35 ссылок. При повторной подготовке неизменённых проекций вызовы Python os.stat(..., follow_symlinks=False) для путей в проекциях: 70 → 35. Счётчик оборачивает настоящий os.stat, не заменяет его ответ. Сохранены inode/mtime/адреса ссылок; проверены удаление устаревшей ссылки, переназначение неправильной, добавление/удаление исходного элемента, висячая ссылка, сохранение лишнего обычного файла и отказ перезаписать существующий файл или каталог. Четыре штатных Python-теста прошли на каждой версии. Сборку Cargo, полноценный gate и время end-to-end не измеряли. Блокировки от параллельного изменения этой приватной проекции не добавляются.

Воспроизведение: python3 -B verify.py before; python3 -B verify.py after. Для штатных тестов в {before,after}/scripts: python3 -B -m unittest test_release_vendor.VendorHarnessTests.test_nonstandard_lib_path_and_private_lock_are_preserved test_release_vendor.VendorHarnessTests.test_source_inputs_and_host_development_profiles_remain_stable test_release_vendor.VendorRunnerScopeTests. Исходный blob 9e4ff40e04b9473e6f2d3fec86b75469a36cfbb8 одинаков в HEAD и в объединённом дереве B168.

Применение: git am 0001-skip-repeat-vendor-symlink-stat.patch
База: 96a2f0cd43d85a1d9b368acd0992e7ebd1861cac
Коммит: a370db8a784185b5be9f54058314606b690991e0
Дерево: 6730bf18e107921127a4c7f7b68772493cc911d0
Компонент комплекта: desktop
