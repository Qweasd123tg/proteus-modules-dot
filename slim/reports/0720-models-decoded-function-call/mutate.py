"""Run the offline probes with intentionally wrong envelopes in private copies."""
from pathlib import Path
import os, shutil, subprocess, sys, tempfile
root=Path(sys.argv[1]).resolve()
probe=Path(__file__).resolve().with_name('call-compare.mjs')
oc=Path('share/opencode-runtime/workflow/opencode-runtime/node_modules')
pi=Path('share/pi-runtime/tool/pi-tools/node_modules')
owner=Path('components/model-runtime-js/tool-call.mjs')
rows=[
    ("retain-raw-duplicate","raw_arguments: null","raw_arguments: JSON.stringify(args)"),
    ("rewrite-null-args","id, name, args, surface: ","id, name, args: args ?? {}, surface: "),
    ("copy-args","id, name, args, surface: ","id, name, args: structuredClone(args), surface: "),
    ("wrong-surface",'surface: "function"','surface: "workflow_function"'),
]
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp);copy=tmp/'variant'
    shutil.copytree(root,copy,ignore=shutil.ignore_patterns('node_modules'))
    for deps in oc,pi:(copy/deps).symlink_to(root/deps,target_is_directory=True)
    paths=[copy/'share'/p/owner for p in ('pi-runtime','opencode-runtime')]
    baseline=paths[0].read_text()
    assert paths[1].read_text()==baseline
    for name,old,new in rows:
        assert baseline.count(old)==1
        for p in paths:p.write_text(baseline.replace(old,new))
        r=subprocess.run([root/oc/'node-linux-x64/bin/node',probe,copy],capture_output=True,
                         env={'HOME':str(tmp),'PATH':os.environ['PATH'],'LANG':'C.UTF-8'},timeout=35)
        assert r.returncode and b'AssertionError' in r.stderr and b'ERR_MODULE_NOT_FOUND' not in r.stderr,r.stderr[:900]
        print(name,'caught',flush=True)
