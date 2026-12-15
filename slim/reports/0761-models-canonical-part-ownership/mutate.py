"""Isolate four incorrect part envelope assignments; never run a provider."""
from pathlib import Path
import os, sys, subprocess as sp, tempfile, shutil
OWNER=Path('components/module-runtime-js/canonical.mjs')
FAULTS=(
 ("wrong-request-scope",'part(part_id, "context_builder", "request", payload);','part(part_id, "context_builder", "conversation", payload);'),
 ("wrong-request-provenance",'part(part_id, "context_builder", "request", payload);','part(part_id, "runtime", "request", payload);'),
 ("wrong-conversation-scope",'part(part_id, provenance, "conversation", payload);','part(part_id, provenance, "request", payload);'),
 ("lost-owner-chosen-id",'return { part_id, provenance, scope, payload };','return { part_id: null, provenance, scope, payload };'),
)
node=str((Path("base")/"workflow/opencode-runtime/node_modules/node-linux-x64/bin/node").resolve())
for tag in sys.argv[1:]:
    candidate=Path(tag+"edit").resolve()
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        for sub in ('components/module-runtime-js','components/model-runtime-js','workflow/opencode-runtime'):
            src=candidate/sub;dst=root/sub;dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(src,dst,copy_function=os.link,symlinks=True)
        original=(candidate/OWNER).read_text()
        for why,good,bad in FAULTS:
            assert original.count(good)==1
            new=root/OWNER.with_suffix(".mutated")
            new.write_text(original.replace(good,bad));new.replace(root/OWNER)
            r=sp.run([node,"part-oracle.mjs",tag,str(root)],capture_output=True,text=True)
            assert r.returncode!=0 and "AssertionError" in r.stderr,(why,r)
            print(tag,why,"caught",flush=True)
        assert (candidate/OWNER).read_text()==original
