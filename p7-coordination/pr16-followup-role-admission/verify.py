"""Exact git replay + tiny source-level red/green admission witness, no Cargo."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess,tempfile

HERE=Path(__file__).resolve().parent
BASE="b657aa95ab8ef9e92f8a7f65aa19925a17960733"
STACK="b606a45ea91961082409fc4ca5e69bf3355d7307"
AFTER="bbe3fdffb3774256279821c3fd07d6fe783ceb9d"
FLOOR=2**31
SOURCES=Path("crates/proteus-core/src/core/agent_control")
PINS={
    "proteus_contracts":("libproteus_contracts-84640e4f0c359d24.rlib","2584b8fb990c0ed2def9385b7575985bf793f94e9069418c20c4dfc08f7fd366"),
    "anyhow":("libanyhow-48a6154f359090a3.rlib","01a4ded22674af8e87437ab7b24436f02bc0c97d12f5033bc84ce47cd2a1a66e"),
    "serde_json":("libserde_json-0c2db38e8ee8b732.rlib","34992d597ee9fe5a8381722df07c986844b5e3eb44daa581bbe7a1e5b2edb3ef"),
}
PATCH=HERE/"0001-recheck-collaboration-role-at-process-admission.patch"
def sha(file):
    with file.open("rb") as r: return hashlib.file_digest(r,"sha256").hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("core-source","p7-prior","p8-prior","rustc","deps","scratch"):
        parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args()
    for name in ("core_source","p7_prior","p8_prior","rustc","deps","scratch"):
        setattr(args,name,getattr(args,name).resolve(strict=True))
    def space():
        assert shutil.disk_usage(args.scratch).free >= FLOOR + 24*2**20
        assert shutil.disk_usage("/tmp").free >= FLOOR + 8*2**20
    space()
    assert sha(args.p7_prior)=="efd3b82eae6c37f7cfafa391ecc0150cf2084ebe30d785e8f52c846631522825"
    assert sha(args.p8_prior)=="82e694ec7c1895e1753e92ecc4359eb059481f92552fe9597b1acb5ff7ba0a19"
    for file,want in PINS.values(): assert sha(args.deps/file)==want, file
    src_objects=subprocess.check_output(["git","-C",args.core_source,"rev-parse","--path-format=absolute","--git-path","objects"],text=True).strip()
    with tempfile.TemporaryDirectory(dir=args.scratch,prefix="p7-role-") as scratch:
        root=Path(scratch); repo=root/"proof.git"
        subprocess.run(["git","init","--bare","-q",repo],check=True)
        env=os.environ|{"GIT_ALTERNATE_OBJECT_DIRECTORIES":src_objects}
        for var in ("GIT_INDEX_FILE","GIT_OBJECT_DIRECTORY","GIT_WORK_TREE"): env.pop(var,None)
        def git(*argv): return subprocess.check_output(["git","--git-dir",repo,*argv],text=True,env=env)
        def apply(path,*argv): return git("apply","--cached","--whitespace=error-all",*argv,path)
        git("read-tree",BASE); apply(args.p7_prior); apply(args.p8_prior)
        assert git("write-tree").strip()==STACK
        apply(PATCH,"--check"); apply(PATCH)
        assert git("write-tree").strip()==AFTER
        git("diff","--cached","--check",STACK)
        apply(PATCH,"--reverse")
        assert git("write-tree").strip()==STACK
        result={}
        for label,tree in (("baseline",STACK),("patched",AFTER)):
            root_src=git("show",f"{tree}:{SOURCES}/mod.rs")
            process=git("show",f"{tree}:{SOURCES}/process/mod.rs")
            spec=git("show",f"{tree}:{SOURCES}/collaboration/spec.rs")
            role_schema=spec[spec.index("fn role_schema("):].split("\n}\n",1)[0]+"\n}"
            role_comment="/// Same admission rule for the advertised role enum"
            target=root_src[root_src.index("fn requested_agent_target("):].split("\n}\n",1)[0]+"\n}"
            role=root_src[root_src.index(role_comment):] if role_comment in root_src else ""
            prepare=process[process.index("    fn prepare("):].split("\n    }\n",1)[0]+"\n    }"
            spawn=process[process.index("    async fn spawn("):].split("let reserve_result",1)[0]
            prelude="\n".join(line for line in spawn.splitlines()
                              if ("requested_agent_target(&request)" in line
                                  or "self.inner.prepare(&request" in line))
            assert len(prelude.splitlines())==2
            source=(HERE/"witness.rs.in").read_text().replace("@ROLE_ADMISSION@",role)
            source=source.replace("@REQUEST_TARGET@",target).replace("@PREPARE@",prepare).replace("@SPAWN_ADMISSION@",prelude)
            source=source.replace("@ROLE_SCHEMA@",role_schema)
            source_path=root/(label+".rs"); source_path.write_text(source)
            exe=root/label
            deps=[bit for n,(f,_) in PINS.items() for bit in ("--extern",f"{n}={args.deps/f}")]
            space()
            subprocess.run([args.rustc,"--edition","2024","--crate-name","collaboration_role_witness",
                            "-L",f"dependency={args.deps}",*deps,source_path,"-o",exe],timeout=25,check=True)
            space()
            rows=subprocess.check_output([exe,label],text=True,timeout=8).splitlines()
            result[label]=rows
        print(json.dumps({"base":STACK,"after":AFTER,"patch_sha256":sha(PATCH),"native_witness":result,
                          "scope":"exact backend admission and role predicate with synthetic model and lease counter; no real service, processes or network"},indent=2))

if __name__=="__main__": main()
