"""Prepare two external consumers without modifying a Proteus source or shipping binaries."""
import argparse, json, shutil, subprocess as sp
from pathlib import Path

P=Path(__file__).resolve().parent
HOST05="0d1b1c2e75c3115977bec9431ebf14987889c3dd"
CORE06="5a379cca4edc236a2994a8ce2c8294b00237d513"
def check_source(root,allowed):
    git=["git","--no-optional-locks","-C",str(root)]
    # Read tracked content and index; a staged tree, not necessarily a commit, is legitimate.
    for tree in allowed:
        test=sp.run([*git,"cat-file","-e",tree+"^{tree}"],capture_output=True)
        if test.returncode:continue
        if sp.run([*git,"diff","--no-ext-diff","--quiet",tree,"--"]).returncode==0:
            extra=sp.check_output([*git,"ls-files","--others","--exclude-standard","-z"])
            if extra:raise ValueError("use a dedicated source checkout without untracked files")
            return tree
    raise ValueError("source does not match the allowed complete tracked tree")
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--worker-core",required=True,type=Path,help="exact 06a prepared Core checkout")
    ap.add_argument("--host-core",type=Path,help="05n for the tested mix; otherwise the same 06a")
    ap.add_argument("--out",required=True,type=Path,help="new scratch directory outside the source checkout")
    a=ap.parse_args()
    w=a.worker_core.resolve();h=(a.host_core or w).resolve();out=a.out.resolve()
    if out.exists() or any(out==p or p in out.parents for p in [w,h,P]):
        raise ValueError("choose a new scratch directory outside source and package")
    wh=check_source(w,[CORE06]);hh=check_source(h,[CORE06,HOST05]);out.mkdir(mode=0o700)
    for name,root,packs in [("worker",w,["proteus-module-sdk"]),("host",h,["proteus-core","proteus-contracts"])]:
        here=out/name;src=here/"src";src.mkdir(parents=True);shutil.copyfile(P/(name+".rs"),src/"main.rs")
        deps='anyhow="1"\nserde_json="1"\n'
        for pack in packs:
            path=root/"crates"/pack
            deps+=pack+'={path='+json.dumps(str(path),ensure_ascii=False)+'}\n'
        if name=="host":deps+='tokio={version="1",features=["rt-multi-thread","time","io-util","net"]}\n'
        (here/"Cargo.toml").write_text('[workspace]\n[package]\nname="p3-'+name+'"\nversion="0.0.0"\nedition="2024"\n[dependencies]\n'+deps,encoding="utf-8")
        shutil.copyfile(root/"Cargo.lock",here/"Cargo.lock")
    (out/"receipt.json").write_text(json.dumps(dict(host_tree=hh,worker_tree=wh),indent=2)+'\n')
    print("host:",hh,"worker:",wh)
if __name__=="__main__":main()
