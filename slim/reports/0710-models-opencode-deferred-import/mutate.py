"""Run synthetic loader probes against known wrong variants in separate copies."""
from pathlib import Path
import shutil, subprocess, sys, tempfile, os

source=Path(sys.argv[1]).resolve()
probe=Path(__file__).resolve().with_name('loaders.mjs')
prefix_path=Path('share/opencode-runtime')
node_deps=prefix_path/'workflow/opencode-runtime/node_modules'
owner=prefix_path/'model/opencode-provider'
mutations=[
 ('no-coalescing','deferred-import.mjs','pending ??= load()','load()','coalesce'),
 ('sticky-error','deferred-import.mjs','.finally(() => { pending = undefined; })','.finally(() => {})','reject'),
 ('poisoned-value','deferred-import.mjs','.then(loaded => cell.value = select(loaded))',
  '.then(loaded => { cell.value = loaded; return select(loaded); })','bad-message'),
 ('extra-await','adapter.mjs','streamParts.value ?? await streamParts.load()','await (streamParts.value ?? streamParts.load())','coalesce'),
 ('shared-flight','deferred-import.mjs','export function deferredImport(load, select) {\n    let pending;',
  'let pending;\nexport function deferredImport(load, select) {','coalesce'),
]
with tempfile.TemporaryDirectory() as temp:
    temp=Path(temp)
    other=temp/'changed'
    shutil.copytree(source,other,ignore=shutil.ignore_patterns('node_modules'))
    (other/node_deps).symlink_to(source/node_deps,target_is_directory=True)
    for name,file,old,new,mode in mutations:
        dst=other/owner/file
        text=dst.read_text()
        assert text.count(old)==1
        dst.write_text(text.replace(old,new))
        trial=subprocess.run([source/node_deps/'node-linux-x64/bin/node',probe,other,mode],capture_output=True,
                             env={'PATH':os.environ['PATH'],'HOME':str(temp),'LANG':'C.UTF-8'},timeout=40)
        assert trial.returncode and b'AssertionError' in trial.stderr and b'ERR_MODULE_NOT_FOUND' not in trial.stderr,trial.stderr[:1024]
        dst.write_text(text)
        print(name,'caught',flush=True)
