"""Four independent role-contract mistakes in scratch copies only."""
from pathlib import Path
import os, sys, subprocess as sp, tempfile, shutil

FAULTS=(
  ("developer-direction",'Developer: "system"','Developer: "assistant"'),
  ("tool-role-confusion",'tool: "Tool"','tool: "User"'),
  ("system-restore-alias",'system: "System"','system: "Developer"'),
  ("role-compatible-empty-lookup",
   'Object.freeze({ user: "User", assistant: "Assistant", tool: "Tool", system: "System" });',
   'Object.freeze(Object.assign(Object.create(null), { user: "User", assistant: "Assistant", tool: "Tool", system: "System" }));'),
)
owner=Path('components/model-runtime-js/opencode/roles.mjs')
node=str((Path("base")/"workflow/opencode-runtime/node_modules/node-linux-x64/bin/node").resolve())
for tag in sys.argv[1:]:
    after=Path(tag+"edit").resolve()
    with tempfile.TemporaryDirectory() as d:
        private=Path(d)
        for sub in ('components/model-runtime-js','components/module-runtime-js','model/opencode-provider','workflow/opencode-runtime'):
            source=after/sub;dest=private/sub;dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(source,dest,copy_function=os.link,symlinks=True)
        original=(after/owner).read_text()
        for name,from_,to in FAULTS:
            assert original.count(from_)==1
            fault=private/owner.with_suffix(".mutation")
            fault.write_text(original.replace(from_,to));fault.replace(private/owner)
            result=sp.run([node,"roles-oracle.mjs",tag,str(private)],capture_output=True,text=True)
            assert result.returncode!=0 and "AssertionError" in result.stderr,(name,result)
            print(tag,name,"caught",flush=True)
        assert (after/owner).read_text()==original
