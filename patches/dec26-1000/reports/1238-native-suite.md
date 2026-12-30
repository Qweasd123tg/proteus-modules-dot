# #1238: накопленный native Markdown Render 284/284

Extensions база `ba68e6742784d662b0d72aa8d53bf869276d03e1`, точная цепочка through #1237 и #1238, tables `50760ade41945391bb7323f49eb333e9c1be688d`, Rust 1.100.1 -O и pinned Cargo.lock deps. Test binary `--test-threads=1`: 284 passed, 0 failed, 0 ignored, 0 measured, 0 filtered out, 126.77s. Включены старые GFM tests, wide-row/witness guard, linked tasks, quotes, nested lists. 12 process/inline-spacing integration tests проверены ранее через #1236; их повтор после #1237–#1238 не производился. Не сравниваем скорость приложения.
