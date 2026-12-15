"""Four independent tool-definition DTO mistakes in temporary copies."""
from pathlib import Path
import os, sys, subprocess as sp, tempfile, shutil

FAULTS=(
  ("schema-field","const inputSchema = tool.input_schema;","const inputSchema = tool.inputSchema;"),
  ("description-field","const description = tool.description;","const description = tool.name;"),
  ("compaction-tag",'return { type: "tool", name, description, inputSchema };','return { name, description, inputSchema };'),
  ("optional-output-schema","...(tool.surface?.output_schema != null ? { outputSchema: tool.surface.output_schema } : {}),",""),
)
owner=Path('components/model-runtime-js/opencode/tool-definition.mjs')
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
            result=sp.run([node,"definition-oracle.mjs",tag,str(private)],capture_output=True,text=True)
            assert result.returncode!=0 and "AssertionError" in result.stderr,(name,result)
            print(tag,name,"caught",flush=True)
        assert (after/owner).read_text()==original
