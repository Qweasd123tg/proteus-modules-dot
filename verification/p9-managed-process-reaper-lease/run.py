"""Exact-source reproduction of a managed launch lease and production Process reaper."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

here=Path(__file__).resolve().parent
pins=json.loads((here/"source-pins.json").read_text())
p=argparse.ArgumentParser(description=__doc__)
for k in ("desktop","deps","scratch"):
    p.add_argument("--"+k,type=Path,required=True)
p.add_argument("--rustc",default="rustc")
a=p.parse_args()
for k in ("desktop","deps","scratch"):
    setattr(a,k,getattr(a,k).resolve(strict=True))
assert min(shutil.disk_usage(q).free for q in (a.scratch,Path("/tmp"))) >= 2**31+12*2**20
patch=here/"process-lease.patch"
assert hashlib.sha256(patch.read_bytes()).hexdigest()==pins["patch_sha256"]
with tempfile.TemporaryDirectory(dir=a.scratch,prefix="managed-process-exact-") as tmp:
    root=Path(tmp)
    for path,h in pins["blobs"].items():
        data=(a.desktop/path).read_bytes()
        assert hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()==h,path
        out=root/path;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(data)
        if path.endswith("process.rs"):
            out.chmod(0o755)
    subprocess.run(["git","apply","--check",str(patch)],check=True,cwd=root)
    subprocess.run(["git","apply",str(patch)],check=True,cwd=root)
    subprocess.run(["git","apply","--reverse","--check",str(patch)],check=True,cwd=root)
    for file in ("witness.rs","process_fixture.rs"):
        shutil.copyfile(here/file,root/"src"/file)
    shutil.copyfile(root/"src/declarative/process/launch_lease.rs",root/"src/launch_lease.rs")
    opts=[a.rustc,"--edition=2024","-C","debuginfo=0","-L","dependency="+str(a.deps)]
    for name,dep in pins["dependencies"].items():
        f=a.deps/dep["filename"]
        with f.open("rb") as fh:
            assert hashlib.file_digest(fh,"sha256").hexdigest()==dep["sha256"],name
        opts += ["--extern",f"{name}={f}"]
    for src,check,result in (("witness.rs","check.py","native.json"),
                             ("process_fixture.rs","process_check.py","process-native.json")):
        exe=root/Path(src).stem
        subprocess.run([*opts,str(root/"src"/src),"-o",str(exe)],check=True,cwd=root,timeout=40)
        assert min(shutil.disk_usage(q).free for q in (root,Path("/tmp"))) >= 2**31
        seen=subprocess.check_output([sys.executable,"-I","-B",str(here/check),
                "--binary",str(exe),"--scratch",str(root)],cwd=root,timeout=30)
        assert json.loads(seen)==json.loads((here/result).read_bytes())
        print(seen.decode(),end="")
