"""Bind draft-media owner fixture to a fresh actual locked TUI A build. No compiler here."""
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
assert diff in ('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
                '2537c24cad2e2b9f3f4132933d606fb49611b09f5c6c3dcd5b3ff9a52cfb3347')
cli=base/'packages/cli-rs'
lock=sha(cli/'Cargo.lock')
assert lock=='09771dfa222e7ebdd07d001c254871ce5e83a7992c5b4be0cc0e7ee5bd36f5c1'
for rel,expected in [
    ('crates/tui/src/prompt/attach.rs','ae2fb42b768801765d8aa588ee3ad3515051b175'),
    ('crates/tui/src/media/model.rs','eb4f39c42df876c4abed44e3a6af2c0abeee4b48'),
    ('crates/ui/src/prompt_input/attach.rs','cb0c96cc85e6b6f0bb8c3ae5e2ac906366f5c643'),
    ('crates/util/src/path.rs','7f6ede6fd52441bf208e0a1d445f19c9f04b791e'),
    ('crates/api/src/generated/mod.rs','8481c79d4759486d03812dc9cf57bfc47bda4caa'),
    ('AGENTS.md','e70a46b3e8907b472a6594868efb447192146d12')]:
    assert git('hash-object',str(cli/rel)).decode().strip()==expected,rel
version=subprocess.check_output([str(rustc),'-vV'],text=True)
assert version.startswith('rustc 1.100.1 ') and 'host: x86_64-unknown-linux-gnu' in version
assert 'commit-hash: 20ddd01716a87c0fcf06ae4752d85a4abc15bcdf' in version
events=[];finished=False
for line in log.read_text().splitlines():
    try: e=json.loads(line)
    except ValueError:continue
    if e.get('reason')=='compiler-artifact':events.append(e)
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
    'opencode_api_types':roots('opencode_api_types',[],lambda e: Path(e['manifest_path']).resolve()==(cli/'crates/api-types/Cargo.toml').resolve(),True),
    'libc':roots('libc',['default','std'],lambda e:'libc@0.2.191' in e['package_id']),
    'serde_json':roots('serde_json',['default','std','preserve_order','raw_value'],lambda e:'serde_json@1.0.157' in e['package_id']),
    'base64':roots('base64',['default','std'],lambda e:'base64@0.23.1' in e['package_id']),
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
files={str(p):{'size':p.stat().st_size,'mtime_ns':p.stat().st_mtime_ns,'sha256':sha(p)} for p in libs+[elf]}
manifest={'base':str(base),'head':head,'diff':diff,'lock_sha256':lock,'cargo_log':str(log),'cargo_log_sha256':sha(log),
 'rustc':str(rustc),'rustc_version':version,'rustc_sha256':sha(rustc),'direct':direct,
 'native_A':str(elf),'native_A_sha256':sha(elf),'native_artifact':artifact,
 'target_dir':str(target),'native_build_start_ns':start_ns,'depdirs':sorted({str(p.parent) for p in libs}),'files':files}
with out.open('x')as f:json.dump(manifest,f,indent=2,sort_keys=True);f.write('\n')
print('NATIVE_MANIFEST',sha(out),len(libs),sum(p.stat().st_size for p in libs))
