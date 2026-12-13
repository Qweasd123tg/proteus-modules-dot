"""Check real portable staging decisions on inert data. No compilers, no ELF tools."""
import contextlib
import hashlib
import io
import itertools
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

root = Path(__file__).resolve().parent
scripts = root / "src/scripts"
tempfile.tempdir = str(root / "tmp")
sys.path.insert(0, str(scripts))

def no_external(event, args):
    if event in ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "socket.connect"):
        raise AssertionError(f"Unexpected external activity: {event}")

sys.addaudithook(no_external)
import test_release_portable_compatibility as f
pins = json.loads((root / "sources.json").read_text())
for file, sha in pins["files"].items():
    data = (root / "src" / file).read_bytes()
    real_sha = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if file == "scripts/portable.py":
        print(file, real_sha)
        if sys.argv[-1] == "candidate":
            continue
    assert real_sha == sha, file
suite = unittest.defaultTestLoader.loadTestsFromModule(f)
result = unittest.TextTestRunner(verbosity=1, stream=sys.stdout).run(suite)
assert result.wasSuccessful() and not result.skipped and result.testsRun
p, s, _ = f.load_portable()
assert set(p.COMPONENTS) == {"desktop", "core", "modules", "extensions"}
outputs = {"desktop": ["bin/proteus-native"], "core": ["bin/proteus", "bin/proteus-tui"],
           "modules": ["bin/module"], "extensions": ["share/extensions/sample/bin/extension"]}
perms = [seq for n in range(5) for seq in itertools.permutations(p.COMPONENTS, n)]
assert len(perms) == 65
cases = []
for condition in ("plain", "legacy", "tui-ro", "core-symlink", "desktop-xattr", "bin-dir-special"):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "base"
        stage = Path(tmp) / "stage"
        f.seed(base, s)
        f.seed(stage, s)
        excluded = set()
        if condition == "legacy":
            (base / "bin/proteus-tui").unlink()
            f.shutil.rmtree(base / "share/licenses/Proteus-tui")
            record = f.record(s)
            del record["sources"]["Proteus-tui"]
            f.put(base / "share/release-sources.json", json.dumps(record))
            assert s.read_record(base) == record
            excluded.add("bin/proteus-tui")
        elif condition == "tui-ro":
            (base / "bin/proteus-tui").chmod(0o555)
            excluded.add("bin/proteus-tui")
        elif condition == "core-symlink":
            (base / "bin/proteus").rename(base / "bin/target")
            (base / "bin/proteus").symlink_to("target")
            excluded.add("bin/proteus")
        elif condition == "desktop-xattr":
            excluded.add("bin/proteus-native")
        elif condition == "bin-dir-special":
            (base / "bin").chmod(0o555)
            excluded.update(outputs["core"]+outputs["desktop"])

        def observe(progs, debug):
            symbols.extend(str(path.relative_to(stage)) for path in progs)
            return set()
        def attrs(path, **_):
            return ["fixture"] if condition == "desktop-xattr" and path == base / "bin/proteus-native" else []

        with patch.object(os, "listxattr", attrs), patch.object(p, "split_symbols", observe):
            for selected in perms:
                symbols = []
                assert p.split_packaged_symbols(stage, selected, stage / "debug") == {}
                wanted = sorted(name for item in selected for name in outputs[item])
                assert symbols == wanted, (condition, selected, symbols, wanted)
                leading = list(itertools.takewhile(lambda n:n in {"core", "desktop"}, selected))
                omitted = sorted({name for n in leading for name in outputs[n]} - excluded)
                ignore = p._ignore_replaced_binaries(base, selected)
                assert bool(ignore) == bool(omitted)
                actual = []
                if ignore:
                    files = [path.name for path in (base / "bin").iterdir()]
                    assert not ignore(base / "share", files)
                    actual = sorted("bin/"+name for name in ignore(base / "bin", files))
                assert actual == omitted, (condition, selected, omitted, actual)
                cases.append((condition, selected, symbols, actual))
        if condition == "bin-dir-special":
            (base / "bin").chmod(0o755)
raw = json.dumps(cases, ensure_ascii=False, separators=(",", ":")).encode()
print(len(cases),len(raw),hashlib.sha256(raw).hexdigest())
(root / (sys.argv[-1]+".json")).write_bytes(raw)
