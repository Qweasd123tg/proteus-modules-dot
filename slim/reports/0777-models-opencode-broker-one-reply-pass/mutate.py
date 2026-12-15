"""Show both compatibility and producer-pass probes reject footprint mistakes."""
from pathlib import Path
import hashlib, os, runpy, sys, subprocess as sp, tempfile, shutil

WORKFLOW=Path("workflow/opencode-runtime/workflow.mjs")
WIRE=Path("share/opencode-runtime")/WORKFLOW
node=str((Path("base")/"workflow/opencode-runtime/node_modules/node-linux-x64/bin/node").resolve())
probe=runpy.run_path("broker-wire.py",run_name="test")["run"]
LOC="const fragments = jsonBroker ? [] : undefined;"
for tag in sys.argv[1:]:
    candidate=Path(tag+"edit").resolve()
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        for sub in ('components/module-runtime-js','components/model-runtime-js','workflow/opencode-runtime'):
            src=candidate/sub;dst=root/sub;dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(src,dst,copy_function=os.link,symlinks=True)
        file=root/WORKFLOW;old=file.read_text()
        assert old.count(LOC)==1
        mutant=file.with_suffix(".mutant");mutant.write_text(old.replace(LOC,"const fragments = [];"));mutant.replace(file)
        r=sp.run([node,"direct-oracle.mjs",tag,str(root)],capture_output=True,text=True)
        assert r.returncode and "AssertionError" in r.stderr,r
        print(tag,"premature in-process snapshot caught",flush=True)
    prefix=Path("installed",tag+"edit").resolve()
    for name,good,bad in [
        ("disabled broker fold",LOC,"const fragments = undefined;"),
        ("reasoning in final output",'if (fragments && kind === "text") fragments.push(delta.text);',
            'if (fragments) fragments.push(delta.text);'),
    ]:
        with tempfile.TemporaryDirectory() as temp:
            sandbox=Path(temp)/'prefix'
            shutil.copytree(prefix,sandbox,copy_function=os.link,symlinks=True)
            file=sandbox/WIRE;old=file.read_text()
            assert old.count(good)==1
            mutant=file.with_suffix(".mutant");mutant.write_text(old.replace(good,bad));mutant.replace(file)
            try:
                raw,_,counts=probe(sandbox)
                assert counts["second"]==[],counts
                assert hashlib.sha256(raw).hexdigest()=="cd240979171541c1d986a823f7f2538890b884b0058a4737870c695538b7c658"
            except AssertionError:
                print(tag,name,"caught",flush=True)
            else:raise AssertionError("uncaught mutant "+name)
