"""Compile the actual package module against a prebuilt Rust SDK for a layout/borrow test."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

target=Path(os.environ["CARGO_TARGET_DIR"])/"debug"
sdk=Path(os.environ["SDK"]) if "SDK" in os.environ else next(target.rglob("libproteus_extension-98e32a3cc7ccf619.rlib"))
serde=next(target.rglob("libserde_json-*.rlib"))
links=sorted({str(path.parent) for pattern in ("*.rlib","*.rmeta","*.so") for path in target.rglob(pattern)})
module=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix="plan-projection-") as folder:
    space=shutil.disk_usage(folder).free
    if space<315*1024*1024:
        raise SystemExit(f"HOLD: scratch for compiler temp needs 315 MiB, has {space}")
    binary=Path(folder)/"projection"
    source=Path(__file__).parent/"projection.rs"
    subprocess.run(["rustc","--edition=2024","-Awarnings","--extern",f"proteus_extension={sdk}","--extern",f"serde_json={serde}",
                    *[flag for path in links for flag in ("-L",f"dependency={path}")],
                    str(source),"-o",str(binary)],
                   env={**os.environ,"ARCH_MODEL":str(module)},check=True)
    subprocess.run([binary],check=True)
