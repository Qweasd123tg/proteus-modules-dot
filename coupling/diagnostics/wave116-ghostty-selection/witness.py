"""Compare exact Ghostty selectors, not Cargo builds."""
import importlib.util
import itertools
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


def load(version):
    spec = importlib.util.spec_from_file_location(version, Path(version) / "scripts/desktop_toolchain.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixed = Path("Desktop-Cargo.toml").read_text()
aliases = """
[package]
name = "proteus-native"
[features]
default = ["alias"]
alias = ["cycle"]
cycle = ["alias", "ghostty-vt"]
ghostty-vt = ["proteus-terminal/ghostty-vt"]
other = []
"""
headless = aliases.replace('default = ["alias"]', 'default = ["other"]')
slices = [(), ("--no-default-features",), ("--all-features",),
          ("--features", "ghostty-vt"), ("--features", "other,alias"),
          ("-F=proteus-native/ghostty-vt",), ("-F", "proteus-terminal/ghostty-vt"),
          ("--features=",), ("-F",), ("--release",), ("--", "--features=ghostty-vt")]
cases = [tuple(itertools.chain.from_iterable(items))
         for items in itertools.product(slices, repeat=3)]
result = []
for name in ("clean", "tree"):
    module = load(name)
    values = []
    reads = 0
    actual_read = Path.read_text

    def counted(path, *args, **kwargs):
        global reads
        reads += 1
        return actual_read(path, *args, **kwargs)

    with TemporaryDirectory() as directory:
        root = Path(directory)
        for text in (fixed, aliases, headless, "[features]\n"):
            (root / "Cargo.toml").write_text(text)
            with patch.object(Path, "read_text", counted):
                values.extend(module.needs_ghostty(root, args) for args in cases)
    print(name, "selections", len(values), "manifest_reads", reads)
    result.append((values, reads))
assert result[0][0] == result[1][0] and result[1][1] < result[0][1]
