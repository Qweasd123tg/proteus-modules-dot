"""Compare separate original scripts/ trees with a single miniature C fixture."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch


def load(version):
    spec = importlib.util.spec_from_file_location(version, Path(version) / "scripts/release_symbols.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


with TemporaryDirectory() as temporary:
    root = Path(temporary)
    c_source = root / "main.c"
    c_source.write_text("int main(void) { return 0; }\n")
    original = root / "original"
    subprocess.run(["cc", "-g", "-Wl,--build-id=sha1", c_source, "-o", original],
                   check=True)
    results = []
    for version in ("clean", "tree"):
        module = load(version)
        folder = root / version
        folder.mkdir()
        program = shutil.copy2(original, folder / "fixture")
        debug_root = folder / "debug"
        with patch.object(module, "_binutils", wraps=module._binutils) as tool:
            assert module.split_symbols([program], debug_root) == {program}
        symbol_file, = debug_root.glob(".build-id/*/*.debug")
        result = {
            "source_readelf": [call.args[1] for call in tool.call_args_list
                               if call.args[0] == "readelf" and call.args[-1] == program],
            "all_metadata_processes": tool.call_count,
            "stripped_sha256": sha256(program.read_bytes()).hexdigest(),
            "debug_sha256": sha256(symbol_file.read_bytes()).hexdigest(),
        }
        print(version, json.dumps(result))
        results.append(result)
    before, after = results
    assert before["source_readelf"] == ["-nW", "-SW"]
    assert after["source_readelf"] == ["-nSW"]
    assert [before["all_metadata_processes"], after["all_metadata_processes"]] == [6, 5]
    for key in ("stripped_sha256", "debug_sha256"):
        assert before[key] == after[key], key
