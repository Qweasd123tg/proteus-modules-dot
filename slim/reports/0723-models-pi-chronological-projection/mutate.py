"""Exercise known wrong history-index lifetimes in safe local test prefixes."""
from pathlib import Path
import os, shutil, subprocess, sys, tempfile
base=Path(sys.argv[1]).resolve()
probe=Path(__file__).resolve().with_name('chronology.mjs')
root=Path('share/pi-runtime')
deps=root/'tool/pi-tools/node_modules'
messages='components/pi-runtime-js/messages.mjs'
compaction='workflow/pi-runtime/compaction.mjs'
projector='export function piHistoryProjector(model) {\n    const names = new Map();'
return_line='return message => piMessage(message, model, names);'
points=[
    ("forget-between-rows",messages,return_line,'return message => piMessage(message, model, new Map());'),
    ("shared-between-conversions",messages,projector,'const names = new Map();\nexport function piHistoryProjector(model) {'),
    ("index-too-far",messages,return_line,'''return message => {
        for (const part of message.parts) {
            const call = part.payload.ToolCall?.call;
            if (call) names.set(call.id, call.name);
        }
        return piMessage(message, model, names);
    };'''),
    ("skip-unchecked",compaction,"messages.forEach(piHistoryProjector(model));","/* unexpected no validation */"),
]
with tempfile.TemporaryDirectory() as d:
    d=Path(d);other=d/'variant'
    shutil.copytree(base,other,ignore=shutil.ignore_patterns('node_modules'))
    (other/deps).symlink_to(base/deps,target_is_directory=True)
    for label,relative,old,new in points:
        p=other/root/relative; txt=p.read_text()
        assert txt.count(old)==1
        p.write_text(txt.replace(old,new))
        r=subprocess.run(['node',probe,other],capture_output=True,timeout=35,env={'HOME':str(d),'PATH':os.environ['PATH'],'PI_OFFLINE':'1','LANG':'C.UTF-8'})
        assert r.returncode and b'AssertionError' in r.stderr and b'ERR_MODULE_NOT_FOUND' not in r.stderr,r.stderr[:1024]
        p.write_text(txt)
        print(label,'caught',flush=True)
