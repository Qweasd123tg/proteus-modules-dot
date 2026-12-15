"""Show the synthetic test rejects formatting regressions in private copies."""
from pathlib import Path
import os, shutil, subprocess, sys, tempfile
base=Path(sys.argv[1]).resolve()
probe=Path(__file__).resolve().with_name('attachment.mjs')
shared=Path('share/opencode-runtime')
deps=shared/'workflow/opencode-runtime/node_modules'
owner='components/model-runtime-js/opencode/inline-attachment.mjs'
cases=[
    ('lose-newlines', owner, '$/s.exec(uri)','$/.exec(uri)'),
    ('change-prefix',owner,';base64,${block.data}',';BASE64,${block.data}'),
    ('rewrite-data',owner,'${block.data}','${String(block.data).trim()}'),
    ('lose-original-mime',owner,'mime: block.mime_type','mime: String(block.mime_type).toLowerCase()'),
]
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    variant=tmp/'changed'
    shutil.copytree(base,variant,ignore=shutil.ignore_patterns('node_modules'))
    (variant/deps).symlink_to(base/deps,target_is_directory=True)
    for name,path,old,new in cases:
        p=variant/shared/path
        source=p.read_text()
        assert source.count(old)==1,old
        p.write_text(source.replace(old,new))
        t=subprocess.run([base/deps/'node-linux-x64/bin/node',probe,variant],env={"HOME":str(tmp),"PATH":os.environ['PATH'],"LANG":"C.UTF-8"},
                         capture_output=True,timeout=45)
        assert t.returncode and b'AssertionError' in t.stderr and b'ERR_MODULE_NOT_FOUND' not in t.stderr,t.stderr[:1000]
        p.write_text(source)
        print(name,'caught',flush=True)
