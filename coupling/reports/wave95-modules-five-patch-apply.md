# Modules: проверка наложения пяти патчей

Точная база Modules `34051698018278e1601defaf248d81fecbdf92c1`, набор патчей из Dot `0eb2408b2ad386f41f77517ea95e1b1b25b11bc2`. В отдельном Git-индексе строго применены #0282, #0339, #0341, #0344 и #0347, в этом порядке. Для #0344 нужен #0282. Затем все пять сняты в обратном порядке; исходное дерево восстановилось побайтно. Рабочие деревья не менялись.

```text
before=d7906c08df16ad3be3f02d09f8f0e1d9e9b42e0f lock=f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
applied 0282-modules-memory-recall-limit-default-metadata tree=d45fc5e7e3a9d8c8875ca520a45cf57a0dc0e290
applied 0339-modules-openai-share-stream-text-position tree=f23aa692861ec9345647051d4d9b8dc9cb42df6e
applied 0341-modules-codex-count-file-ref-text-without-copy tree=6c22f9e820f517eb4338b0a1c64337608a1bbd42
applied 0344-modules-memory-tool-specs-without-store tree=a5e3331ec31587cccb44d10bd4c599ebe77e6f12
applied 0347-modules-openai-index-only-freeform-call-ids tree=f3c0c2466f31b9640bf02983d4a42e9d0b6c5a2f
applied_lock=f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
reversed=d7906c08df16ad3be3f02d09f8f0e1d9e9b42e0f lock=f9b03e653d7bda504f336c1cf1e87a3a7ba7e9e2
```

Во всех слоях неизменный `Cargo.lock`. Проверена совместимость наложения только этих пяти патчей. Совместная сборка или тесты всей серии не запускались; нативные результаты отдельных патчей приведены в их отчётах.
