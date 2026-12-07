#!/usr/bin/env python3
"""Link the exact SDK example source from already-built pinned Rust inputs."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

p = argparse.ArgumentParser(description=__doc__)
for arg in ("source", "toolchain", "target-debug", "output"):
    p.add_argument("--" + arg, type=Path, required=True)
a = p.parse_args()
src, toolchain, debug, out = [x.resolve() for x in (a.source, a.toolchain, a.target_debug, a.output)]
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
assert not out.exists() and out.parent.is_dir()
for directory in (out.parent, Path("/tmp")):
    assert shutil.disk_usage(directory).free >= (2 << 30) + (25 << 20)
assert sha(src) in {
    "97d622af90832f7392308b91d5c7cbba26ce6672e78e1d0d037a4024016d3514",
    "0cb147f698051a3c8a497f93f757ee15e081c642b2231f86b27293912631e623",
}
deps = {
    "anyhow": ("libanyhow-48a6154f359090a3.rlib", "92a93fdc33a7f8dd6c20449baa36b6e1adb2bf7c8880bf6171d9b7a7283e07b3"),
    "proteus_module_sdk": ("libproteus_module_sdk-a13abf2453b08f3b.rlib", "899c66b33a7069f8b21346060b959bec122e727046dd806f3a9769dd654022d2"),
    "rusqlite": ("librusqlite-f68471f733489a2a.rlib", "8f466a9673aeab1c4913ebe92356d0267d2388b1e8c7576c44f3e714fb8c52b3"),
    "serde": ("libserde-b2b785a2bb8cfefd.rlib", "b9ca6f0414be5faccc6b6aae082ed940e2157fa051fc63359b0b1956748c478f"),
    "serde_json": ("libserde_json-d39cdbb471aaebe9.rlib", "0875ea37ff4d297e26be311426ba6bafcf0909355a0391f4386715b6bd1a0caa"),
}
static = {
    "ring-4f0dbe1685576d07/out/libring_core_0_17_14_.a": "673aecd95f4bbb9cf16957a7baf48115725f2860a6fb256e526052bcc8cf2279",
    "libsqlite3-sys-1a7d8142692d35f0/out/libsqlite3.a": "fbc4ae29b13a0f39930658f98e0e1d865f1d9892772c8a7d0314ad8d1f994d0f",
}
cmd = [str(toolchain / "bin/rustc"), "--edition=2024", "-C", "opt-level=0", "-C", "debuginfo=0",
       "-L", f"dependency={debug / 'deps'}"]
for file, checksum in static.items():
    path = debug / "build" / file
    assert sha(path) == checksum, path.name
    cmd += ["-L", f"native={path.parent}"]
for name, (file, checksum) in deps.items():
    path = debug / "deps" / file
    assert sha(path) == checksum, path.name
    cmd += ["--extern", f"{name}={path}"]
with tempfile.TemporaryDirectory(dir=out.parent) as temp:
    env = {"PATH": f"{toolchain}/bin:{toolchain}/lib/rustlib/x86_64-unknown-linux-gnu/bin/gcc-ld:/usr/bin:/bin",
           "HOME": temp, "TMPDIR": temp, "XDG_CONFIG_HOME": temp, "XDG_CACHE_HOME": temp, "LC_ALL": "C.UTF-8"}
    subprocess.run(cmd + ["--crate-name", "proteus_example_stateful_counter", "-o", str(out), str(src)],
                   cwd=temp, env=env, check=True, timeout=30)
print(sha(out))
