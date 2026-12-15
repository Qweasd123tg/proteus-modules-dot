"""Compile the actual Plan model against a contrived retention/status matrix."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
MUTATIONS=[
    ("keep-rejected-payload", '"failed" | "denied" | "interrupted" => Self::Rejected',
     '"failed" | "denied" | "interrupted" => Self::Unknown', "retention"),
    ("discard-any-unknown-payload",
     'Self::Rejected,\n            _ => Self::Unknown,',
     'Self::Rejected,\n            _ => Self::Rejected,', "retention"),
    ("declare-a-draft-accepted", '"running" => Self::Draft,',
     '"running" => Self::Accepted,', "accepted status"),
    ("never-show-valid-live-draft", "self == Self::Accepted || (drafts && self == Self::Draft)",
     "self == Self::Accepted", "live selection"),
    ("compact-unrelated-tools", '(tool.str("name") == "update_plan").then(||',
     "true.then(||", "accepted status"),
]

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("models",type=Path,help="directory with {base,stack}-{before,after}.rs")
    ap.add_argument("sdk",type=lambda p:Path(p).resolve())
    ap.add_argument("json",type=lambda p:Path(p).resolve())
    ap.add_argument("target",type=lambda p:Path(p).resolve())
    args=ap.parse_args()
    deps=sorted({p.parent for suffix in ("*.rlib","*.rmeta","*.so") for p in args.target.rglob(suffix)})
    with tempfile.TemporaryDirectory(prefix="plan-status-probe-") as directory:
        tmp=Path(directory)
        (tmp/"main.rs").write_bytes((HERE/"probe.rs").read_bytes())
        model=tmp/"model.rs"
        exe=tmp/"probe"
        def run(s, stock):
            model.write_text(s)
            flags=["--cfg=stock_lookup"] if stock else []
            subprocess.run([os.environ.get("RUSTC","rustc"),"--edition=2024",
                            "-Cstrip=debuginfo","-Awarnings",*flags,
                            "--extern",f"proteus_extension={args.sdk}",
                            "--extern",f"serde_json={args.json}",
                            *[f for d in deps for f in ("-L",f"dependency={d}")],
                            str(tmp/"main.rs"),"-o",str(exe)],check=True)
            return subprocess.run([exe],capture_output=True,text=True,timeout=10)
        control=None
        for v in ("base-before","base-after","stack-before","stack-after"):
            s=(args.models/f"{v}.rs").read_text()
            result=run(s,v.startswith("base-"))
            assert result.returncode==0,result.stderr
            control=result.stdout if control is None else control
            assert result.stdout==control
            print(v,len(result.stdout.splitlines()),hashlib.sha256(result.stdout.encode()).hexdigest(),flush=True)
        after=(args.models/"stack-after.rs").read_text()
        for name,old,new,expected in MUTATIONS:
            assert after.count(old)==1,name
            result=run(after.replace(old,new),False)
            assert result.returncode!=0 and expected in result.stderr,(name,result.stderr)
            print("caught",name,"in",expected,flush=True)

if __name__=="__main__":
    main()
