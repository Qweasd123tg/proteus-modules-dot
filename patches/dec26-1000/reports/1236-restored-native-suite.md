# #1236: повторный полный release suite после восстановления стенда

30 декабря 2026. Официальные rustc/cargo/rust-std 1.100.1 установлены с SHA256, исходники заново получены из Git. Extensions база `ba68e6742784d662b0d72aa8d53bf869276d03e1`, detached cumulative worktree, точная индексированная композиция #1180/#1189/#1194/#1197/#1202/#1206/#1215/#1227/#1229/#1230/#1231/#1233/#1236. inlines `4d368d5bbc6aade949ac80cefc9913373ec33618`, quote `ded9e40296c541d9df6469f07baa486190f029ae`, wrapped `3978d3367f4ba8b3710072a3568498d737cf72b3`, render `4534354726795c0da2f9ae11633120bb7919bb07`, fences `2733b888009b6671df93dfd981edec874acc4847`.

Команда `CARGO_BUILD_JOBS=1 cargo test --locked --release -p extension-markdown-render -- --test-threads=1`.

- 282 unit/native PASS, 0 failed, 153.94s.
- 1 inline spacing integration PASS, 0 failed, 0.03s.
- 11 actual process integration PASS, 0 failed, 1.90s (real process fences, large history/drafts/links, reopen, revision, exact text).

Итого 294/294 тестов накопленного Markdown Render package. Это новая успешная проверка после потери предыдущего локального незавершённого прогона, не сравнение общей скорости и не полноценный Desktop/GPU benchmark. Рабочие ветки приложений и пины не менялись.
