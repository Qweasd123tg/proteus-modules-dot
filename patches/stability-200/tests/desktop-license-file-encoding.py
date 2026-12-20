#!/usr/bin/env python3
"""Paired checks against the actual Desktop license-check CLI under C locale."""
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

before, after = [str(Path(p).resolve()) for p in sys.argv[1:3]]
clauses = runpy.run_path(before)["MIT_CLAUSES"]
env = dict(os.environ, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
env.pop("PYTHONIOENCODING", None)

def launch(path, root, mode):
    return subprocess.run([sys.executable, "-B", path, root], env=dict(env, PYTHONUTF8=mode),
                          capture_output=True, timeout=5)

for trial in range(3):
    for case in ("allowed-rust", "forbidden-rust", "manifest", "mit", "invalid-rust", "ascii"):
        with TemporaryDirectory() as d:
            root = Path(d)
            cargo = '[package]\nname="demo"\nversion="1.0.0"\nlicense="Apache-2.0"\n'
            if case == "manifest":
                cargo += 'description="Проверка"\n'
            (root/"Cargo.toml").write_text(cargo, encoding="utf-8")
            for f in ("LICENSE-APACHE", "LICENSE-GPL"):
                (root/f).write_text("inert root notice fixture", encoding="ascii")
            if case in {"allowed-rust", "forbidden-rust"}:
                origin = "crates/gpui/src/foo.rs" if case=="allowed-rust" else "crates/forbidden/src/Foo.rs"
                (root/"lib.rs").write_text(f"// Адаптировано из Zed: {origin}\n", encoding="utf-8")
            if case == "invalid-rust":
                (root/"lib.rs").write_bytes(b"// not UTF-8 \xff")
            if case == "mit":
                vendor = root/"vendor"/"fixture"
                vendor.mkdir(parents=True)
                (vendor/"Cargo.toml").write_text(cargo.replace("Apache-2.0", "MIT"), encoding="utf-8")
                (vendor/"LICENSE").write_text("Copyright (c) Автор\n" + "\n".join(clauses), encoding="utf-8")
            old, new, utf8 = launch(before, root, "0"), launch(after, root, "0"), launch(before, root, "1")
            if case=="ascii":
                assert old.returncode==new.returncode==0 and old.stdout==new.stdout==b"licenses ok\n"
            else:
                assert old.returncode!=0 and b"UnicodeDecodeError" in old.stderr, old
            if case in {"allowed-rust", "manifest", "mit"}:
                assert new.returncode==utf8.returncode==0 and new.stdout==utf8.stdout==b"licenses ok\n"
            elif case=="forbidden-rust":
                assert new.returncode==utf8.returncode==1 and new.stderr==utf8.stderr
                assert b"GPL code of Zed" in new.stderr
            elif case=="invalid-rust":
                assert new.returncode!=0 and b"UnicodeDecodeError" in new.stderr
print("18 paired fixture cases: UTF-8 inputs, strict invalid-byte and GPL refusal, ASCII parity")
