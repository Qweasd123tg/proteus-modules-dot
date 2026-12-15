"""Validate the oracle with isolated data-contract mistakes."""
from pathlib import Path
import os, sys, subprocess as sp, tempfile, shutil
OWNER=Path('components/model-runtime-js/opencode/tool-result-content.mjs')
FAULTS=(
 ("missing-leading-output",'[text(result.output)]','[]'),
 ("collapse-json-boundary",'if (!strictInlineImages && block.type === "json")','if (block.type === "json")'),
 ("wrong-inline-MIME",'(typeof block.mime_type === "string" && /^image\\//i.test(block.mime_type) && typeof block.data === "string")','(typeof block.data === "string")'),
 ("wrong-sparse-semantics",
    'if (strictInlineImages) (result.content ?? []).forEach(block => { projected.push(contentBlock(block, true)); });',
    'if (strictInlineImages) { for (const block of result.content ?? []) projected.push(contentBlock(block, true)); }'),
 ("wrong-model-refusal",'Unsupported model tool-result content: ','Incorrect content refusal: '),
)
node=str((Path("base")/"workflow/opencode-runtime/node_modules/node-linux-x64/bin/node").resolve())
for tag in sys.argv[1:]:
    candidate=Path(tag+"edit").resolve()
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        for sub in ('components/module-runtime-js','components/model-runtime-js','model/opencode-provider','workflow/opencode-runtime'):
            src=candidate/sub;dst=root/sub;dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(src,dst,copy_function=os.link,symlinks=True)
        original=(candidate/OWNER).read_text()
        for why,good,bad in FAULTS:
            assert original.count(good)==1,(why,good)
            new=root/OWNER.with_suffix(".mutated")
            new.write_text(original.replace(good,bad));new.replace(root/OWNER)
            r=sp.run([node,"tool-content-oracle.mjs",tag,str(root)],capture_output=True,text=True)
            assert r.returncode!=0 and "AssertionError" in r.stderr,(why,r)
            print(tag,why,"caught",flush=True)
        assert (candidate/OWNER).read_text()==original
