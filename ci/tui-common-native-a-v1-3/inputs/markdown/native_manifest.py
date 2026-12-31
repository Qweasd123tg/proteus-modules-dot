"""Bind Markdown export fixture to one clean actual locked TUI A build. No compiler."""
from pathlib import Path
import hashlib,json,subprocess,sys
assert len(sys.argv)==7, 'BASE CARGO_JSON_LOG RUSTC OUTPUT TARGET_DIR BUILD_START_NS'
base,log,rustc,out,target=map(lambda p:Path(p).resolve(),sys.argv[1:6])
start_ns=int(sys.argv[6])
assert start_ns>0 and log.stat().st_mtime_ns>=start_ns and target.is_dir() and not out.exists()
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def git(*args):return subprocess.check_output(['git','-C',str(base),*args])
assert not git('diff','--cached','--name-only','HEAD').strip(), 'staged source'
assert not git('ls-files','--others','--exclude-standard').strip(), 'untracked source'
head=git('rev-parse','HEAD').decode().strip()
assert head=='ce0fb189766649bf7780018b6e11c98e517b1fb9'
diff=hashlib.sha256(git('diff','--binary')).hexdigest()
assert diff=='e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'
cli=base/'packages/cli-rs'
lock=sha(cli/'Cargo.lock')
assert lock=='09771dfa222e7ebdd07d001c254871ce5e83a7992c5b4be0cc0e7ee5bd36f5c1'
for rel,expected in [
    ('crates/api/src/client.rs','ca97e610f04aefe01402e33cfed5e46772fa987b'),
    ('crates/api/src/generated/mod.rs','8481c79d4759486d03812dc9cf57bfc47bda4caa'),
    ('crates/api-types/src/de.rs','bc758c32ce528b36466201c4c1c272ce8c553fe1'),
    ('crates/tui/src/routes/session/actions.rs','8788b97eaf0b0f54886395e369b015089cd9eeef'),
    ('crates/tui/src/dialogs/session_list.rs','8a50e69da04f13e48bcea8a5497134cfa3192713'),
    ('AGENTS.md','e70a46b3e8907b472a6594868efb447192146d12')]:
    assert git('hash-object',str(cli/rel)).decode().strip()==expected,rel
assert not (cli/'crates/tui/src/routes/session/actions/markdown_export.rs').exists()
version=subprocess.check_output([str(rustc),'-vV'],text=True)
assert version.startswith('rustc 1.100.1 ') and 'host: x86_64-unknown-linux-gnu' in version
assert 'commit-hash: 20ddd01716a87c0fcf06ae4752d85a4abc15bcdf' in version
events=[];scripts=[];finished=False
for line in log.read_text().splitlines():
    try: e=json.loads(line)
    except ValueError:continue
    if e.get('reason')=='compiler-artifact':events.append(e)
    if e.get('reason')=='build-script-executed':scripts.append(e)
    if e.get('reason')=='build-finished':
        assert e.get('success') is True
        finished=True
assert finished,'missing successful final Cargo event'
def roots(name,required,predicate,exact=False):
    found={}
    for e in events:
        features=set(e['features'])
        if e['target']['name']!=name or not predicate(e):continue
        if not set(required)<=features or (exact and features!=set(required)):continue
        for p in e['filenames']:
            if not p.endswith('.rlib'):continue
            path=str(Path(p).resolve())
            entry={'path':path,'package_id':e['package_id'],'features':sorted(features),
                   'manifest_path':str(Path(e['manifest_path']).resolve())}
            assert path not in found or found[path]==entry
            found[path]=entry
    assert len(found)==1,(name,found)
    return next(iter(found.values()))
direct={
    'opencode_api':roots('opencode_api',[],lambda e:Path(e['manifest_path']).resolve()==(cli/'crates/api/Cargo.toml').resolve(),True),
    'opencode_api_types':roots('opencode_api_types',[],lambda e:Path(e['manifest_path']).resolve()==(cli/'crates/api-types/Cargo.toml').resolve(),True),
    'opencode_util':roots('opencode_util',['ring'],lambda e:Path(e['manifest_path']).resolve()==(cli/'crates/util/Cargo.toml').resolve()),
    'libc':roots('libc',['default','std'],lambda e:'libc@0.2.191' in e['package_id']),
    'serde':roots('serde',['derive','default','std'],lambda e:'serde@1.0.229' in e['package_id']),
    'serde_json':roots('serde_json',['default','std','preserve_order','raw_value'],lambda e:'serde_json@1.0.157' in e['package_id']),
}
native=[e for e in events if e['target']['name']=='all' and 'test' in e['target']['kind']
        and e['profile'].get('test') is True
        and ('opencode-tui@0.1.0' in e['package_id'] or '/crates/tui#' in e['package_id']) and e.get('executable')]
assert len(native)==1 and native[0]['fresh'] is False,native
artifact=native[0]
assert Path(artifact['manifest_path']).resolve()==(cli/'crates/tui/Cargo.toml').resolve()
assert Path(artifact['target']['src_path']).resolve()==(cli/'crates/tui/tests/all/main.rs').resolve()
elf=Path(artifact['executable']).resolve()
assert elf.is_relative_to(target) and elf.stat().st_mtime_ns>=start_ns
with elf.open('rb') as f:assert f.read(4)==b'\x7fELF'
libs=sorted({Path(p).resolve() for e in events for p in e['filenames'] if p.endswith(('.rlib','.so'))})
assert all(Path(v['path']) in libs for v in direct.values()) and elf.is_file() and all(p.is_relative_to(target) for p in libs)
# Preserve actual target-local Cargo native search paths (e.g. ring).
# System paths are recorded separately and not injected into rustc.
native_dirs=set();external_native=set()
for script in scripts:
    for entry in script.get('linked_paths',[]):
        kind,_,location=entry.partition('=')
        if not location:location=kind
        path=Path(location).resolve()
        if path.is_relative_to(target):
            assert path.is_dir(),path
            native_dirs.add(path)
        else:external_native.add(str(path))
native_files=sorted({p.resolve() for path in native_dirs for p in path.rglob('*') if p.is_file()})
assert all(p.is_relative_to(target) for p in native_files)
files={str(p):{'size':p.stat().st_size,'mtime_ns':p.stat().st_mtime_ns,'sha256':sha(p)}
       for p in sorted(set(libs+[elf]+native_files))}
manifest={'base':str(base),'head':head,'diff':diff,'lock_sha256':lock,'cargo_log':str(log),'cargo_log_sha256':sha(log),
 'rustc':str(rustc),'rustc_version':version,'rustc_sha256':sha(rustc),'direct':direct,
 'native_A':str(elf),'native_A_sha256':sha(elf),'native_artifact':artifact,
 'target_dir':str(target),'native_build_start_ns':start_ns,'depdirs':sorted({str(p.parent) for p in libs}),
 'native_dirs':sorted(map(str,native_dirs)),'external_native_dirs':sorted(external_native),
 'native_files':list(map(str,native_files)),'files':files}
with out.open('x')as f:json.dump(manifest,f,indent=2,sort_keys=True);f.write('\n')
print('NATIVE_MANIFEST',sha(out),len(libs),sum(p.stat().st_size for p in libs))
