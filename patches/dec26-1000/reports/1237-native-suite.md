# #1237: полный нативный набор тестов накопленного Markdown Render

Extensions база `ba68e6742784d662b0d72aa8d53bf869276d03e1`, точная chain восстановлена из Git через #1236, затем #1237. Проверенные blobs checklist `a2bdcd41ade8242441c0b9c25172d49134ceb967`, fences `0ff482638b18608c906ca55bd12f638f773268f3`, inlines `5bec754a351a45711077a86852f35668f298c94d`. Rust 1.100.1 -O, exact Cargo.lock dependencies из предыдущего release build.

Native unit test binary из исходников, 283 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; 206.13s, --test-threads=1. Включены старые flat/loose/styled checklist, новый linked task proof, все прежние GFM/quote/Markdown tests. 12 process/spacing integration tests из #1236 прошли в предыдущем exact Cargo suite; после #1237 они ещё не пересобраны. Не сравнение скорости приложения.
