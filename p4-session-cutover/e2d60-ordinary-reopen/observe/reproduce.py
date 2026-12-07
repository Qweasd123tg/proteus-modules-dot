"""Run the two focused tests from patched Modules using the recorded E2d58 rlibs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()

p = argparse.ArgumentParser()
p.add_argument("--source", type=Path, required=True)
p.add_argument("--deps", type=Path, required=True)
p.add_argument("--rustc", type=Path, required=True)
a = p.parse_args()
deps = a.deps.resolve(strict=True)
c = a.source.resolve(strict=True) / "storage/session-storage/src/service/handoff/cutover"
f = c / "observation_lock.rs"
assert digest(f) == "1d735906f846be6aa362a9c569ec56bd5ab67854f2aabb690956b56b11f746f7"
s = c.with_suffix(".rs").read_text().split("\nfn checked_dir(", 1)[1].split("\n}", 1)[0]
assert hashlib.sha256(s.encode()).hexdigest() == "9bb001c936501d12522f15b9ceaa886aa794b35edcf9dcaaf715374ed8d37483"
cached = {
    "librecord_store-f16e124d7d743e3a.rlib": "cbfb67c10ceb1e56b6b96349a8069e0561929349e9eb2eb5c3b703fa45e2577a",
    "libanyhow-c50917e32fabd7c6.rlib": "8d9e141de9eb50ee908aff18fcc10240cc3b4b9713d0965533e9749cd211fb3d",
    "liblibc-869c4c9877cfded4.rlib": "1d9d752b140f4475a12cfafb0b402e3d6f8088b4d7336d38e37ce949224af82e",
    "libtempfile-5750fdb7fe0a6dea.rlib": "5f8eb2eba86fcbb94826f55c4f8cec6dea8861b480f407f3fa4bd42de1fe7f44",
}
externs = []
for name, expected in cached.items():
    assert digest(deps / name) == expected
    externs.extend(["--extern", f"{name[3:].split('-')[0]}={deps / name}"])
with tempfile.TemporaryDirectory() as tmp:
    if shutil.disk_usage(tmp).free < (2072 << 20):
        raise SystemExit("not enough scratch space")
    d = Path(tmp)
    harness = d / "native.rs"
    harness.write_text(
        "mod service { mod handoff { mod cutover { use std::{fs,path::Path,os::unix::fs::PermissionsExt}; "
        "use anyhow::{Result,ensure}; fn checked_dir(" + s + "\n}\n#[path="
        + json.dumps(str(f), ensure_ascii=False) + "] mod observation_lock; } } }"
    )
    env = dict(os.environ, TMPDIR=tmp)
    subprocess.run([a.rustc, "--edition", "2024", "--crate-name", "installed_observation_test",
                    "--test", harness, "-o", d / "test", "-C", "debuginfo=0",
                    "-L", f"dependency={deps}", *externs], env=env, check=True)
    subprocess.run([d / "test", "--test-threads", "1"], env=env, check=True)
