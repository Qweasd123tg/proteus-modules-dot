# Desktop: список синтетических файлов использует тип из обхода каталога

База `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`. Патч `reuse-chat-space-directory-entry-types.patch`, SHA-256 `346d996bf09c8786bea5de71686a520cabe3f0987d376085bfa713d02938bb5b`.

Фикстура chat-spaces использует `scandir` вместо отдельного `Path.is_dir()` для каждого обычного элемента. Для ссылок оставлена прежняя проверка, включая рабочие, оборванные и зацикленные ссылки. Разрешение пути в рамках workspace, сортировка и поля ответа не менялись.

`python3 -B witness.py`: оба ответа на **516 элементов** совпали, поэлементные вызовы Python `Path.stat()` снизились **516 → 3** (остались три ссылки). Это счётчик вызовов Python, не измерение системных вызовов или времени: на некоторых файловых системах `scandir` уточняет тип сам.

`python3 -B -m unittest discover -s examples/performance/chat-spaces -p test_fixture.py -k workspace_listing_reuses -k files_listing_and_content -k prepare_separates -v`: **2/2 до, 3/3 после**. Новый контроль красный на базе только по лишним определениям типа. Строгое применение и откат прошли. Проверялись синтетические каталоги и локальный тестовый HTTP, не Desktop, Cargo или CI.

[Проверка обхода](../diagnostics/wave118-chat-space-directory/witness.py).
