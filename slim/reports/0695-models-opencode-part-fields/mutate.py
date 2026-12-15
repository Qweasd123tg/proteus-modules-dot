"""Mutation check on private copies, never editing the supplied prefixes."""
from pathlib import Path
import subprocess, tempfile, shutil, sys, os
src=Path(__file__).resolve().parent/'fields.mjs'
before,after=[Path(s).resolve() for s in sys.argv[1:]]
relative=Path('share/opencode-runtime')
nodepath=relative/'workflow/opencode-runtime/node_modules'
rules=relative/'model/opencode-provider/part-fields.mjs'
mutants=[
("omit-namespace","namespace: 'both'", "namespace: 'read'"),
("omit-metadata","providerMetadata: 'both'", "providerMetadata: 'read'"),
("omit-false","source[key] !== undefined","source[key]"),
("forget-signature","encrypted: 'read',",""),
("copy-unknown","cache: 'read'","cache: 'read', future: 'read'"),
("save-cache","cache: 'read'","cache: 'both'"),
]
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    copy=tmp/'test'
    shutil.copytree(after,copy,ignore=shutil.ignore_patterns("node_modules"))
    (copy/nodepath).symlink_to(after/nodepath,target_is_directory=True)
    text=(after/rules).read_text()
    for name,old,new in mutants:
        assert text.count(old)==1
        (copy/rules).write_text(text.replace(old,new))
        run=subprocess.run([before/nodepath/'node-linux-x64/bin/node',src,before,copy],env={'PATH':os.environ['PATH'],'HOME':str(tmp),'LANG':'C.UTF-8'},
                           capture_output=True,timeout=25)
        assert run.returncode and ('AssertionError' in run.stderr.decode() or 'Error: should not save cache' in run.stderr.decode()), run.stderr[:512]
        print(name,'caught',flush=True)
