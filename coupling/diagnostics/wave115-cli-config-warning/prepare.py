from pathlib import Path

for name, configs, other in [("synthetic-small", 12, 80), ("synthetic-large", 1000, 2000)]:
    target = Path(name)
    target.mkdir()
    (target / "config.toml").touch()
    for i in range(configs):
        (target / f"{i:05}-synthetic-профиль.toml").touch()
    for i in range(other):
        (target / f"{i:05}-not-config.txt").touch()
