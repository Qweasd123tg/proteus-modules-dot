"""Exact source replay and lightweight native validation. No Cargo or product build."""
from pathlib import Path
import argparse, hashlib, json, os, subprocess, tempfile

HERE=Path(__file__).resolve().parent
BASE="b657aa95ab8ef9e92f8a7f65aa19925a17960733"
FIXED="a784cd3bd338c77416bd4e7d6a91e697c77c0b57"
TREE_ROOT=Path("crates/proteus-core/src/core/agent_control")
EXTERNS={
    "proteus_contracts":"libproteus_contracts-84640e4f0c359d24.rlib",
    "anyhow":"libanyhow-48a6154f359090a3.rlib",
    "serde_json":"libserde_json-0c2db38e8ee8b732.rlib",
    "tokio":"libtokio-02d38e3f29f78167.rlib",
    "async_trait":"libasync_trait-aa04ef679dbd2b1d.so",
}
FILES=("history.rs","process/pool.rs","collaboration/control.rs","collaboration/message.rs",
       "collaboration/reservation.rs","collaboration/spec.rs")
PATCH=HERE/"0001-report-original-helper-runtime-closed.patch"
def sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for option in ("core-source","rustc","deps","scratch"):
        p.add_argument("--"+option, type=Path, required=True)
    args=p.parse_args()
    source,rustc,build,scratch=(x.resolve(strict=True) for x in
                               (args.core_source,args.rustc,args.deps,args.scratch))
    objects=subprocess.check_output(
        ["git","-C",str(source),"rev-parse","--path-format=absolute","--git-path","objects"],
        text=True).strip()
    with tempfile.TemporaryDirectory(prefix="p7-expiry-",dir=scratch) as temp:
        root=Path(temp)
        repo=root/"isolated.git"
        subprocess.run(["git","init","--bare","--quiet",str(repo)],check=True)
        external=os.environ|{"GIT_ALTERNATE_OBJECT_DIRECTORIES":objects}
        for key in ("GIT_INDEX_FILE","GIT_OBJECT_DIRECTORY","GIT_WORK_TREE"):
            external.pop(key,None)
        def git(*command,decode=True):
            data=subprocess.check_output(["git","--git-dir",str(repo),*map(str,command)],env=external)
            return data.decode().strip() if decode else data
        git("read-tree",BASE)
        git("apply","--cached","--check","--whitespace=error-all",PATCH)
        git("apply","--cached","--whitespace=error-all",PATCH)
        git("diff","--cached","--check",BASE)
        assert git("write-tree")==FIXED
        materialized=root/"source"
        for name in FILES:
            path=materialized/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(git("show",f"{FIXED}:{TREE_ROOT/name}",decode=False))
        helpers=root/"collaboration-helpers.rs"
        mod=git("show",f"{FIXED}:{TREE_ROOT/'collaboration/mod.rs'}",decode=False)
        helpers.write_bytes(mod[mod.index(b"fn spawn_monitor("):])
        git("apply","--cached","--reverse",PATCH)
        assert git("write-tree")==BASE
        main=root/"witness.rs"
        main.write_text((HERE/"witness.rs.in").read_text()
                        .replace("@ROOT@",str(materialized)).replace("@HELPERS@",str(helpers)))
        exe=root/"p7-expiry-witness"
        extern=[bit for name,filename in EXTERNS.items() for bit in ("--extern",f"{name}={build/filename}")]
        subprocess.run([str(rustc),"--edition","2024","--crate-name","p7_expiry_witness",
                        "-L",f"dependency={build}",*extern,str(main),"-o",str(exe)],check=True)
        witness=subprocess.check_output([exe],text=True).strip()
        print(json.dumps({"base":BASE,"result_tree":FIXED,"patch_sha256":sha(PATCH),
              "native_witness":witness,"fixtures":"no process spawned and no app/network/Cargo",
              "rustc":subprocess.check_output([rustc,"--version"],text=True).strip(),
              "rlib_or_proc_macro_sha256":{n:sha(build/f) for n,f in EXTERNS.items()}},indent=2))
if __name__=="__main__": main()
