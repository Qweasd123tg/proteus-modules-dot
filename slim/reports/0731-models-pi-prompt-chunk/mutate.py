"""Run the offline probe against wrong prompt-chunk projections in isolated copies."""
from pathlib import Path
import os, shutil, subprocess, sys, tempfile

base=Path(sys.argv[1]).resolve()
probe=Path(__file__).resolve().with_name('chunks.mjs')
root=Path('share/pi-runtime')
deps=root/'tool/pi-tools/node_modules'
owner=root/'components/pi-runtime-js/prompt-chunk.mjs'
cases=[
    ('different-marker','"pi/prompt"','"pi/prompt-v2"'),
    ('different-render-mode','render_mode: "verbatim"','render_mode: "summary"'),
    ('trim-raw-content','path, content, render_mode:','path, content: content.trim(), render_mode:'),
    ('collapse-unknown-markers','chunk.metadata?.[promptMarker]',
     '(["append", "system"].includes(chunk.metadata?.[promptMarker]) ? chunk.metadata[promptMarker] : undefined)'),
]
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp); copy=tmp/'different'
    shutil.copytree(base,copy,ignore=shutil.ignore_patterns('node_modules'))
    (copy/deps).symlink_to(base/deps,target_is_directory=True)
    original=(copy/owner).read_text()
    for name,a,b in cases:
        assert original.count(a)==1
        (copy/owner).write_text(original.replace(a,b))
        run=subprocess.run(['node',probe,copy],env={'PATH':os.environ['PATH'],'HOME':str(tmp),'LANG':'C.UTF-8','PI_OFFLINE':'1'},
                           capture_output=True,timeout=40)
        assert run.returncode and b'AssertionError' in run.stderr and b'ERR_MODULE_NOT_FOUND' not in run.stderr,run.stderr[:1200]
        print(name,'caught',flush=True)
