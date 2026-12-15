"""Test-only bad forwarding and DTO shapes against both offline source lanes."""
from pathlib import Path
import os, sys, subprocess as sp, tempfile, shutil
OWNER=Path('components/module-runtime-js/workflow-events.mjs')
FAULTS=(
 ("extra-promise-turn","const emit = (hostCall, event) =>","const emit = async (hostCall, event) =>"),
 ("wrong-context-count","chunks: context.chunks.length","chunks: context.chunks.length + 1"),
 ("renamed-model-field","{ ModelResponseReceived: { finish_reason } }","{ ModelResponseReceived: { reason: finish_reason } }"),
 ("cloned-direct-output","{ TurnFinished: { output } }","{ TurnFinished: { output: { ...output } } }"),
)
for tag in sys.argv[1:]:
    candidate=Path(tag+"edit").resolve()
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        for sub in ('components/module-runtime-js','components/model-runtime-js','components/pi-runtime-js',
                    'workflow/opencode-runtime','workflow/pi-runtime','tool/pi-tools'):
            src=candidate/sub;dst=root/sub;dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(src,dst,copy_function=os.link,symlinks=True)
        original=(candidate/OWNER).read_text()
        for why,good,bad in FAULTS:
            assert original.count(good)==1,(why,good)
            new=root/OWNER.with_suffix(".mutant")
            new.write_text(original.replace(good,bad));new.replace(root/OWNER)
            r=sp.run(["node","events-oracle.mjs",tag,str(root)],capture_output=True,text=True)
            assert r.returncode!=0 and "AssertionError" in r.stderr,(why,r)
            print(tag,why,"caught",flush=True)
        assert (candidate/OWNER).read_text()==original
