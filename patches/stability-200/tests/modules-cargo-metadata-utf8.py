"""Exercise the exact Modules test CLI with a local Cargo subprocess double."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

before, after = [str(Path(i).resolve()) for i in sys.argv[1:3]]
cargo_code = r'''import json, os, sys
if sys.argv[1:]==["metadata","--locked","--format-version=1"]:
    if os.environ["FIXTURE_MODE"]=="invalid":
        sys.stdout.buffer.write(b"{\xff}")
    else:
        desc="\u041f\u0440\u043e\u0432\u0435\u0440\u043a\u0430" if os.environ["FIXTURE_MODE"]=="unicode" else "ASCII"
        row={"name":"proteus-core","manifest_path":"/fixture/harness/crates/proteus-core/Cargo.toml","description":desc}
        sys.stdout.buffer.write(json.dumps({"packages":[row]},ensure_ascii=False).encode("utf-8"))
elif sys.argv[1:]==["test","--locked","-p","rg-search"]:
    assert os.environ["PROTEUS_TEST_HARNESS_ROOT"]=="/fixture/harness"
    print("COMPLETE")
else:
    raise AssertionError(sys.argv)
'''
with TemporaryDirectory() as base:
    cargo = Path(base)/"cargo"
    cargo.write_text(f"#!{sys.executable}\n"+cargo_code, encoding="utf-8")
    cargo.chmod(0o755)
    for mode in ("ascii", "unicode", "invalid"):
        for locale in ("0","1"):
            for patched, script in enumerate((before,after)):
                env = dict(os.environ, PATH=base+os.pathsep+os.environ["PATH"], LC_ALL="C",
                           PYTHONUTF8=locale, PYTHONCOERCECLOCALE="0", FIXTURE_MODE=mode)
                env.pop("PROTEUS_TEST_HARNESS_ROOT",None)
                result = subprocess.run([sys.executable,"-B",script,"-p","rg-search"],env=env,
                                        capture_output=True,timeout=8)
                expect = mode!="invalid" and (mode!="unicode" or locale=="1" or patched)
                assert (result.returncode==0)==bool(expect), result
                assert (result.stdout==b"COMPLETE\n")==bool(expect), result
                if not expect: assert b"UnicodeDecodeError" in result.stderr, result
print("12 CLI runs; Unicode metadata succeeds in ASCII locale; corrupt bytes still fail")
