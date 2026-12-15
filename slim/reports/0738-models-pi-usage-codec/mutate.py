"""Prove the usage oracle rejects counter faults on both candidate trees."""
from pathlib import Path
import os, sys, subprocess as sp, tempfile, shutil
faults=[
 ('read-cache', 'const cacheRead = "cached_input_tokens";','const cacheRead = "cache_creation_input_tokens";'),
 ('cached-input-total', 'value.input + value.cacheRead + value.cacheWrite','value.input + value.cacheRead'),
 ('zero-reasoning', 'value?.[reasoning] != null','value?.[reasoning]'),
 ('double-count-reasoning','totalTokens: (value?.[input] ?? 0) + (value?.[output] ?? 0),',
  'totalTokens: (value?.[input] ?? 0) + (value?.[output] ?? 0) + (value?.[reasoning] ?? 0),'),
]
owner=Path('components/pi-runtime-js/usage.mjs')
for tag in sys.argv[1:]:
    candidate=Path(tag+'edit').resolve()
    with tempfile.TemporaryDirectory() as tmp:
        private=Path(tmp)
        for sub in ('components/pi-runtime-js','components/model-runtime-js','model/pi-provider'):
            source=candidate/sub;dst=private/sub;dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(source,dst,symlinks=True,copy_function=os.link)
        actual=(candidate/owner).read_text()
        for label,good,bad in faults:
            assert actual.count(good)==1,label
            fault=private/owner.with_suffix('.mutation')
            fault.write_text(actual.replace(good,bad))
            fault.replace(private/owner)
            trial=sp.run(['node','usage-oracle.mjs',tag,str(private)],capture_output=True,text=True)
            assert trial.returncode!=0 and 'AssertionError' in trial.stderr,(label,trial)
            print(tag,label,'caught',flush=True)
        assert (candidate/owner).read_text()==actual
