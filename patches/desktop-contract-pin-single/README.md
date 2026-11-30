# Desktop: одна закреплённая ревизия Core Contracts

Desktop и `proteus-client-common` теперь наследуют одну запись `workspace.dependencies`, вместо того чтобы закреплять одинаковый Git SHA каждый в своём манифесте. Это исключает случайное расхождение двух прямых зависимостей. Оба пакета по-прежнему зависят от Contracts напрямую; промежуточный re-export не нужен. Ревизия, lockfile, API и поведение не меняются.

База Desktop `a49db80a3fe01ca6f3e4721e4ef86543cd1b7e1d`; pin Contracts `7cbc7206f03fac130d05bed2844de275476fedc8`. Проверены прямое и обратное наложение. `python3 verify-metadata.py BEFORE_CHECKOUT AFTER_CHECKOUT` сравнивает реальные Cargo package/dependency metadata и lockfile. Совпало после нормализации путей checkout.

178 тестов скриптов Desktop прошли. В изолированной сборке настоящего `client-common` с точной Git-ревизией Core и одинаковым отдельным lockfile из локального кэша до и после прошли по пять Rust-тестов. Это не полная сборка Desktop: точный workspace Cargo offline на обеих версиях остановился на отсутствующем в кэше `alacritty_terminal`. Память и время не измерялись.
