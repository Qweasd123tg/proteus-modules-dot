"""Mutate display semantics only in disposable hardlinked snapshots."""
from pathlib import Path
import os, sys, subprocess as sp, tempfile, shutil

FAULTS=(
  ("wrong-unicode-whitespace",r'/\P{White_Space}/u.test(text)',r'/\S/u.test(text)'),
  ("missing-text-phase",'TextDelta: { message_id, phase: null, text }','TextDelta: { message_id, text }'),
  ("unexpected-reasoning-phase",'ReasoningDelta: { message_id, text }','ReasoningDelta: { message_id, phase: null, text }'),
  ("wrong-reasoning-event",'ReasoningDelta: { message_id, text }','TextDelta: { message_id, text }'),
)
owner=Path('components/model-runtime-js/visible-delta.mjs')
for tag in sys.argv[1:]:
    after=Path(tag+"edit").resolve()
    with tempfile.TemporaryDirectory() as d:
        private=Path(d)
        for sub in ('components/model-runtime-js','components/pi-runtime-js','model/pi-provider','model/opencode-provider','tool/pi-tools'):
            source=after/sub;dest=private/sub;dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(source,dest,copy_function=os.link,symlinks=True)
        original=(after/owner).read_text()
        for name,from_,to in FAULTS:
            assert original.count(from_)==1
            fault=private/owner.with_suffix(".mutation")
            fault.write_text(original.replace(from_,to));fault.replace(private/owner)
            result=sp.run(["node","visible-oracle.mjs",tag,str(private)],capture_output=True,text=True)
            assert result.returncode!=0 and "AssertionError" in result.stderr,(name,result)
            print(tag,name,"caught",flush=True)
        assert (after/owner).read_text()==original
