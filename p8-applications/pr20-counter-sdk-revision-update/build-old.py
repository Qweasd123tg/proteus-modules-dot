#!/usr/bin/env python3
"""Link the existing counter source once against the verified historical SDK dependencies."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

OLD = "63f8571997f0b1525826fe1223a58b457f1d8218"
PIN = "fcb1164fb162415a7cf790fd307b2e037d7175c7f42d09ac2ede8c6f416bbfab"
SOURCE = "97d622af90832f7392308b91d5c7cbba26ce6672e78e1d0d037a4024016d3514"
FLOOR = 2 << 30
CRATES = {
    "anyhow": "libanyhow-48a6154f359090a3.rlib",
    "proteus_module_sdk": "libproteus_module_sdk-d06793b05643e3b9.rlib",
    "rusqlite": "librusqlite-f68471f733489a2a.rlib",
    "serde": "libserde-6455e549495d5c5a.rlib",
    "serde_json": "libserde_json-1b64da3c5b7b8b80.rlib",
}

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def check(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for field in ("cargo-events", "target-debug", "toolchain", "example-source", "lock", "out"):
        ap.add_argument("--" + field, required=True, type=lambda p: Path(p).resolve(strict=True))
    a = ap.parse_args()
    check(digest(a.example_source) == SOURCE, "counter source differs from receipt")
    checked = set()
    for raw in a.cargo_events.read_text().splitlines():
        if not raw.startswith("{"):
            continue
        data = json.loads(raw)
        crate = data.get("target", {}).get("name")
        if data.get("reason") != "compiler-artifact" or crate not in CRATES:
            continue
        if CRATES[crate] not in [Path(name).name for name in data["filenames"]]:
            continue
        if crate == "proteus_module_sdk":
            check(f"?rev={OLD}#" in data["package_id"] and data["features"] == [],
                  "compiler receipt has the wrong old SDK revision or features")
        checked.add(crate)
    check(checked == set(CRATES), "missing pinned historical linker inputs")
    inputs = {crate: a.target_debug / "deps" / name for crate, name in CRATES.items()}
    pins = {crate: digest(path) for crate, path in inputs.items()}
    check(pins["proteus_module_sdk"] == PIN, "old SDK rlib digest mismatch")
    native = a.target_debug / "build" / "libsqlite3-sys-1a7d8142692d35f0" / "out"
    native_sha = digest(native / "libsqlite3.a")
    with a.lock.open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check(shutil.disk_usage(a.out).free >= FLOOR + (120 << 20)
              and shutil.disk_usage("/tmp").free >= FLOOR + (8 << 20), "insufficient free disk")
        elf = a.out / "proteus-example-stateful-counter"
        check(not elf.exists(), "use an unused output directory")
        with tempfile.TemporaryDirectory(dir=a.out, prefix="rustc-") as temp:
            env = {key: temp for key in ("TMPDIR", "HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME")}
            prefix = a.toolchain
            env.update(PATH=f"{prefix}/bin:{prefix}/lib/rustlib/x86_64-unknown-linux-gnu/bin/gcc-ld:/usr/bin:/bin",
                       LC_ALL="C.UTF-8")
            exe = prefix / "bin/rustc"
            version = subprocess.check_output([exe, "--version"], text=True, env=env).strip()
            cmd = [exe, "--edition=2024", "-C", "opt-level=0", "-C", "debuginfo=0",
                   "-L", f"dependency={a.target_debug / 'deps'}", "-L", f"native={native}"]
            for crate, path in sorted(inputs.items()):
                cmd.extend(("--extern", f"{crate}={path}"))
            cmd.extend(("--crate-name", "proteus_example_stateful_counter", "-o", elf, a.example_source))
            workspace_min, tmp_min = shutil.disk_usage(a.out).free, shutil.disk_usage("/tmp").free
            started = time.monotonic()
            with tempfile.TemporaryFile(dir=temp) as log, subprocess.Popen(cmd, env=env, cwd=a.out,
                                                 stdout=log, stderr=log, stdin=subprocess.DEVNULL) as child:
                while child.poll() is None:
                    workspace_min = min(workspace_min, shutil.disk_usage(a.out).free)
                    tmp_min = min(tmp_min, shutil.disk_usage("/tmp").free)
                    if min(workspace_min, tmp_min) < FLOOR or time.monotonic() - started > 30:
                        child.kill()
                        child.wait()
                        raise RuntimeError("disk floor or compiler time limit reached")
                    time.sleep(.025)
                if child.returncode != 0:
                    log.seek(0)
                    redacted = re.sub(rb"/[^ \n\r:()]+/", b"<local>/", log.read(8_000)).decode(errors="replace")
                    raise RuntimeError(f"native compiler returned {child.returncode}: {redacted}")
            workspace_min = min(workspace_min, shutil.disk_usage(a.out).free)
            tmp_min = min(tmp_min, shutil.disk_usage("/tmp").free)
            check(min(workspace_min, tmp_min) >= FLOOR, "below disk floor after native compile")
    check(elf.stat().st_size > 0, "missing linked old counter")
    print(json.dumps({"sdk_core": OLD, "sdk_features": [], "counter_source_sha256": SOURCE,
                      "build_mode": "one rustc link from preserved Cargo artifacts, not Cargo",
                      "rustc": version, "binary_sha256": digest(elf), "binary_bytes": elf.stat().st_size,
                      "dependency_sha256": pins, "sqlite_archive_sha256": native_sha,
                      "min_free_workspace_bytes": workspace_min, "min_free_tmp_bytes": tmp_min}, indent=2))

if __name__ == "__main__":
    main()
