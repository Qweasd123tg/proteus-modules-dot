"""Reproduce the narrow native controller test from the patched exact tree."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

here = Path(__file__).resolve().parent
receipt = json.loads((here/"native.json").read_text())
a = argparse.ArgumentParser(description=__doc__)
a.add_argument("--core-source",type=Path,required=True)
a.add_argument("--deps",type=Path,required=True)
a.add_argument("--scratch",type=Path,required=True)
a.add_argument("--rustc",default="rustc")
p = a.parse_args()
repo = p.core_source.resolve(strict=True)
deps = p.deps.resolve(strict=True)
scratch = p.scratch.resolve(strict=True)
assert min(shutil.disk_usage(s).free for s in (scratch,Path("/tmp"))) >= 2**31+12*2**20
with tempfile.TemporaryDirectory(dir=scratch,prefix="synthetic-controller-") as td:
    root=Path(td)
    shutil.copyfile(here/"check.rs",root/"check.rs")
    for name,oid in receipt["source_git_blobs"].items():
        s=subprocess.check_output(["git","-C",str(repo),"show",
              receipt["tree"]+":crates/proteus-core/src/core/agent_control/"+name])
        assert hashlib.sha1(f"blob {len(s)}\0".encode()+s).hexdigest()==oid
        if name=="collaboration/control.rs":
            cut=b"\n#[cfg(test)]\nmod tests {"
            assert s.count(cut)==1
            s=s.split(cut)[0]+b"\n"
        q=root/"agent_control"/name
        q.parent.mkdir(parents=True,exist_ok=True)
        q.write_bytes(s)
    x=root/"test"
    cmd=[p.rustc,"--edition=2024","--crate-name","p6_shutdown_control","--test",
         "-C","debuginfo=0","-L","dependency="+str(deps)]
    for name,fn in receipt["dependency_filenames"].items():
        q=deps/fn
        with q.open("rb") as f:
            assert hashlib.file_digest(f,"sha256").hexdigest()==receipt["dependencies_sha256"][name]
        cmd+=["--extern",name+"="+str(q)]
    cmd+=[str(root/"check.rs"),"-o",str(x)]
    subprocess.run(cmd,check=True,cwd=root,timeout=45)
    assert min(shutil.disk_usage(s).free for s in (scratch,Path("/tmp"))) >= 2**31
    result=subprocess.check_output([str(x),"--test-threads=1"],cwd=root,text=True,timeout=10)
    assert "2 passed; 0 failed" in result,result
    print(result)
