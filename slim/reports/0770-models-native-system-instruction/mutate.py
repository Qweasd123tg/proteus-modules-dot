"""Small fake-runtime oracle failures without touching live providers or source variants."""
from pathlib import Path
import os, sys, subprocess as sp, tempfile, shutil
CANONICAL=Path('components/module-runtime-js/canonical.mjs')
PI_COMPACTION=Path('workflow/pi-runtime/compaction.mjs')
FAULTS=(
 (CANONICAL,'wrong-rank','NATIVE_SYSTEM_PRIORITY = 100','NATIVE_SYSTEM_PRIORITY = 101'),
 (CANONICAL,'wrong-instruction-kind','return { kind: "System", text, priority: NATIVE_SYSTEM_PRIORITY };',
  'return { kind: "Developer", text, priority: NATIVE_SYSTEM_PRIORITY };'),
 (CANONICAL,'wrong-field-order','return { kind: "System", text, priority: NATIVE_SYSTEM_PRIORITY };',
  'return { kind: "System", priority: NATIVE_SYSTEM_PRIORITY, text };'),
 (PI_COMPACTION,'lost-legacy-wire-order','{ kind: "System", priority: NATIVE_SYSTEM_PRIORITY, text }',
  '{ kind: "System", text, priority: NATIVE_SYSTEM_PRIORITY }'),
)
for tag in sys.argv[1:]:
    candidate=Path(tag+"edit").resolve()
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        for sub in ('components/module-runtime-js','components/model-runtime-js','components/pi-runtime-js',
                    'workflow/opencode-runtime','workflow/pi-runtime','tool/pi-tools'):
            src=candidate/sub;dst=root/sub;dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(src,dst,copy_function=os.link,symlinks=True)
        for file,why,good,bad in FAULTS:
            original=(candidate/file).read_text()
            assert original.count(good)==1,(why,good)
            private=root/file
            new=private.with_suffix(".mutated")
            new.write_text(original.replace(good,bad));new.replace(private)
            r=sp.run(["node","instruction-oracle.mjs",tag,str(root)],capture_output=True,text=True)
            assert r.returncode!=0 and "AssertionError" in r.stderr,(why,r)
            new.write_text(original);new.replace(private)
            print(tag,why,"caught",flush=True)
        assert all((root/file).read_bytes()==(candidate/file).read_bytes() for file,_,_,_ in FAULTS)
