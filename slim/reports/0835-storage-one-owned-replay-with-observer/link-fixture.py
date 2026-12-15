"""Link the repository's physical journal fixture from its pinned build artifacts."""
from pathlib import Path
import hashlib,json,subprocess,sys
v,inventory,temp=sys.argv[1:]
tree=Path(v).resolve();target=Path(temp)/('worker-'+v)
events=[json.loads(row) for row in Path(inventory).read_text().splitlines() if row.strip()]
libs={}
dirs=set(); native=set()
for event in events:
    if event['reason']=='compiler-artifact':
        n=event['target']['name']
        if event.get('executable') and n=='proteus-session-storage-module':
            assert Path(event['target']['src_path']).resolve().is_relative_to(tree)
            assert event['fresh'] is False
            installed=Path(event['executable']).resolve()
            (Path(temp)/('conversation-'+v)).symlink_to(installed)
            print(hashlib.sha256(installed.read_bytes()).hexdigest(),installed,'stock package binary')
        for f in event['filenames']:
            f=Path(f)
            if f.suffix in ['.rlib','.so','.rmeta']:
                dirs.add(f.parent)
            if f.suffix=='.rlib' and n in ['anyhow','session_storage','proteus_module_sdk','record_store']:
                assert n not in libs
                if n in ['session_storage','record_store']:
                    assert Path(event['target']['src_path']).resolve().is_relative_to(tree)
                    assert event['fresh'] is False
                libs[n]=f
    elif event['reason']=='build-script-executed':
        assert isinstance(event['linked_paths'],list)
        native.update(event['linked_paths'])
assert all(n in libs for n in ['anyhow','session_storage','proteus_module_sdk','record_store'])
entry=Path(v)/'components/process-module/src/journal_fixture.rs'
assert 'run(test_storage::load)' in entry.read_text()
exe=['rustc','--edition','2024','--crate-name','proteus_journal_fixture','-C','debuginfo=0','-C','strip=symbols','-o',str(target),str(entry)]
for d in sorted(dirs):exe.extend(['-L',f'dependency={d}'])
for d in sorted(native):exe.extend(['-L',d])
for n in ['anyhow','proteus_module_sdk','session_storage']:exe.extend(['--extern',f'{n}={libs[n]}'])
subprocess.run(exe,check=True)
for f in [entry,entry.with_name('test_storage.rs'),*libs.values(),target]:
    print(hashlib.sha256(f.read_bytes()).hexdigest(),f)
