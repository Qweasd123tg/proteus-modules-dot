# #1239: полный нативный набор Markdown tests

30 декабря 2026. Отчёт не отдельный production patch. Базовый SHA Extensions ba68e6742784d662b0d72aa8d53bf869276d03e1, точная композиция через DOT #1238 и #1239, inlines.rs post 4d925790579937fd44386c4c1c549af3054b777d. SHA256 #1239 5d2c10a17f9dd80ed2dfac41e95fafd5ec5e62f0cc513195b6cbea16f6c3d62f.

Фактическая проверка: rustc 1.100.1 --edition=2024 -O --test, из полного исходного пакета markdown-render/src/main.rs с реально полученными locked release rlib proteus_extension, markdown, anyhow, serde_json (source-level native unit binary). Запуск всех тестов --test-threads=1. TUI отдельная integration build; это не замер CPU.

```
285 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 92.24s
```

Подтверждена полная unit suite после #1239. Extension SDK отдельный wire process, Desktop native GPU/FPS, whole-app память не проверены этим запуском.