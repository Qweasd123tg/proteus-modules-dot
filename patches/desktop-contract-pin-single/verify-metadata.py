"""Compare the native Cargo workspace manifests without resolving registry crates."""
import json
from pathlib import Path
import subprocess
import sys


def read(root):
    result = subprocess.check_output([
        "cargo", "metadata", "--locked", "--offline", "--format-version", "1", "--no-deps",
    ], cwd=root, text=True)
    return json.loads(result.replace(str(root), "<CHECKOUT>"))


a, b = (Path(arg).resolve() for arg in sys.argv[1:])
assert read(a) == read(b)
assert (a / "Cargo.lock").read_bytes() == (b / "Cargo.lock").read_bytes()
print("Cargo package/dependency metadata and lockfile match")
