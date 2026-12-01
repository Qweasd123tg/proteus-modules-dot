"""Read census at the real portable CLI entrypoint; no component is executed."""
from collections import Counter
import hashlib
import importlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

source, packages = [Path(arg).resolve() for arg in sys.argv[1:]]
sys.path.insert(0, str(source / "scripts"))
portable = importlib.import_module("portable")
from runtime_paths import desktop_compatibility
from test_release_portable_compatibility import seed, snapshot

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    portable.BUILD = root / "build"
    portable.PORTABLE = portable.BUILD / "Proteus"
    base = root / "ready-base"
    compat = desktop_compatibility(source)
    seed(base, importlib.import_module("portable_state"),
         protocol=compat["desktop_protocol"], features=compat["desktop_features"])
    dst = base / "share/extensions"
    shutil.rmtree(dst)
    specs = sorted(packages.glob("*/extension.json"))
    assert len(specs) > 1, "expected several packaged extension manifests"
    for manifest in specs:
        spec = json.loads(manifest.read_text())
        package = dst / manifest.parent.name
        package.mkdir(parents=True)
        shutil.copy2(manifest, package / manifest.name)
        command = Path(spec["command"][0])
        assert not command.is_absolute() and ".." not in command.parts
        executable = package / command
        executable.parent.mkdir(parents=True, exist_ok=True)
        executable.write_text("inert executable fixture\n")
        executable.chmod(0o755)
    before = snapshot(base)
    counts = Counter()
    read = Path.read_text
    def observe(path, *args, **kwargs):
        if path.name == "extension.json" and path.is_relative_to(portable.BUILD):
            counts[path.parent.name] += 1
        return read(path, *args, **kwargs)
    with patch.object(Path, "read_text", observe):
        portable.main(["--reuse-binaries", "--base", str(base), "--no-archive"])
    assert before == snapshot(base) == snapshot(portable.PORTABLE)
    assert set(counts) == {path.parent.name for path in specs}
    assert len(set(counts.values())) == 1
    digest = hashlib.sha256()
    for path, (body, mode) in sorted(before.items()):
        digest.update(json.dumps([path, mode, hashlib.sha256(body).hexdigest()]).encode())
    print(json.dumps({"extension_manifests": len(counts), "stage_reads": sum(counts.values()),
                      "result_snapshot_sha256": digest.hexdigest()}))
