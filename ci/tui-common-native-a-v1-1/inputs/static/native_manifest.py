"""Bind recovery fixture to a fresh actual locked TUI A build. No compiler here."""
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
for rel,expected in [('crates/ui/src/select.rs','f9f6c6bec6cd452e7e67977e7880519084c7fa46'),
    ('crates/ui/src/fuzzy.rs','d3c25faf894c5c6cb173dd6d61e906253939e8ee'),
    ('crates/ui/src/fuzzy/accents.rs','10b25675e63e7c33b4bb75fb63f4566af3b0832f')]:
    assert git('hash-object',str(cli/rel)).decode().strip()==expected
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
def roots(name,features,predicate):
    found=[]
    for e in events:
        if e['target']['name']==name and sorted(e['features'])==sorted(features) and predicate(e):
            found.extend(Path(p).resolve() for p in e['filenames'] if p.endswith('.rlib'))
    found=sorted(set(found))
    assert len(found)==1,(name,found)
    return found[0]
api=roots('opencode_api_types',[],lambda e:'opencode-api-types@0.1.0' in e['package_id'] or '/api-types#' in e['package_id'])
libc=roots('libc',['default','std'],lambda e:'libc@0.2.191' in e['package_id'])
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
assert api in libs and libc in libs and elf.is_file() and all(p.is_relative_to(target) for p in libs)
files={str(p):{'size':p.stat().st_size,'mtime_ns':p.stat().st_mtime_ns,'sha256':sha(p)} for p in libs+[elf]}
manifest={'base':str(base),'head':head,'diff':diff,'lock_sha256':lock,'cargo_log':str(log),'cargo_log_sha256':sha(log),
 'rustc':str(rustc),'rustc_version':version,'rustc_sha256':sha(rustc),'api_types':str(api),'libc':str(libc),
 'native_A':str(elf),'native_A_sha256':sha(elf),'native_artifact':artifact,
 'target_dir':str(target),'native_build_start_ns':start_ns,'depdirs':sorted({str(p.parent) for p in libs}),'files':files}
with out.open('x')as f:json.dump(manifest,f,indent=2,sort_keys=True);f.write('\n')
print('NATIVE_MANIFEST',sha(out),len(libs),sum(p.stat().st_size for p in libs))
