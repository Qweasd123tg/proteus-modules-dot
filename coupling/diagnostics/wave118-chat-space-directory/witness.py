"""Compare the same synthetic directory and count Python Path.stat calls."""
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch


def load(version):
    path = Path(version) / "examples/performance/chat-spaces/workspace.py"
    spec = importlib.util.spec_from_file_location(version, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


with TemporaryDirectory() as directory:
    root = Path(directory).resolve()
    (root / "Folder").mkdir()
    (root / "alias").symlink_to("Folder", target_is_directory=True)
    (root / "dangling").symlink_to("absent")
    (root / "loop").symlink_to("loop")
    for index in range(512):
        (root / f"synthetic-{index:04}.txt").touch()
    source = SimpleNamespace(workspace=str(root))
    results = []
    actual_stat = Path.stat
    for version in ("clean", "tree"):
        module = load(version)
        checked = []

        def observe(path, *args, **kwargs):
            if path.parent == root:
                checked.append(path.name)
            return actual_stat(path, *args, **kwargs)

        with patch.object(Path, "stat", observe):
            result = module.listing(source, "")
        print(version, "entries", len(result["entries"]), "per_entry_path_stat", len(checked))
        results.append((result, checked))
    assert results[0][0] == results[1][0]
    assert len(results[0][1]) == 516 and sorted(results[1][1]) == ["alias", "dangling", "loop"]
