# P9: воспроизводимая упаковка уже готовых файлов

При повторной упаковке одного и того же набора файлов внешний SHA‑256 архива мог измениться. В заголовок gzip попадало время упаковки, а внутрь tar — время файлов и учётные данные сборщика. Это добавляло шум при сравнении артефактов.

Патч задаёт одинаковые значения для этих полей, сохраняет содержимое, режимы файлов (в том числе бит запуска), относительные символические ссылки и атомарную замену архива. Проверка SHA готового файла при smoke не меняется. Воспроизводимость предполагает те же имена, байты, режимы, ссылки и совместимую версию упаковщика; это не воспроизводимая компиляция компонентов.

Desktop: `f6edc7231940092f83b4f99b05ed24acb20cf3d2` → дерево `c34c94c0f59b19e9e8a66eebfada8e37a873cf23`. SHA‑256 патча: `e443dd6b37c14e6405e5853d3349f13eee09afe3797462b2009f06ad1cf8f30d`. Обратное применение проверено.

На исходнике новый тест подтвердил расхождение байтов. С патчем **11/11** тестов модуля прошли. Из них четыре прямо проверяют поведение упаковки: воспроизводимость, сохранение прежнего архива при ошибке, права создаваемого файла и охват операции блокировкой. Полный набор: `python3 -B -m unittest -q test_portable_serialization` в каталоге `scripts`. Использовались только временные каталоги, текст и символические ссылки. Реальные бинарники не упаковывались, установка и полный Portable не проверялись.

```
git apply --check /path/to/0001-deterministic-portable-envelope.patch
git apply /path/to/0001-deterministic-portable-envelope.patch
cd scripts
python3 -B -m unittest -v \
  test_portable_serialization.PortableSerializationTests.test_archive_bytes_ignore_build_clock_and_local_ownership \
  test_portable_serialization.PortableSerializationTests.test_archive_failure_preserves_previous_and_cleans_temporary \
  test_portable_serialization.PortableSerializationTests.test_new_archive_keeps_normal_creation_permissions \
  test_portable_serialization.PortableSerializationTests.test_lock_covers_snapshot_assembly_publication_and_archive
```
