#!/usr/bin/env python3
"""Offline, ordinary STOCK predecessor; never invokes a transfer, never opens a real chat."""
import contextlib, hashlib, json, os, re, runpy, select, shutil, signal, subprocess, sys, tempfile, time, uuid
from pathlib import Path

CORE = ('pr11e2el-stock/exact-native/proteus','f8677a2b5943d779ff2a5fdf4c484ac04d7405b246ab3a1337f5f2125bab6f1f')
STORAGE = ('pr11e2eh-stand/exact-native/proteus-session-storage-module','6bdfcd3de8ef1ebc3d9d7742c7540e2cec6c463f6968ca90e77a3f73976df333')
REFERENCE = ('pr11ah-reference/target/debug/proteus-reference-module','2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c')
HELP = ('pr11e2ea-public/product_smoke.py','45326c4cc388c66466866cb9c0924c655e18c9877641eee61f533a7f43f098ec')
INSTALL = {
 'install.sh':'617b1849ccc2f67c0af36bad26536481028915cf18e8d9077c60fc4657052ebb',
 'scripts/test_install_staging.py':'6bfcc8a7163a9ee998b7e877f33a1af0d1354f833f1657f9efa67b4208087579',
 'scripts/build_module.py':'dd6c98be493750c60a3c66f9528ca14a5ccc453d8f936e1f4a1d420f3f91a026',
 'scripts/sources.py':'9894a103674ad078f013bc49250ebcd6cfdf96263332374473a06ce874929b58',
 'repositories.json':'26bb41cfe711c25cc4d96816d08d2f8b7c22d73665d36ed5d59406a40c703b52'}
FLOOR=2*1024**3

def ck(condition, reason):
    if not condition: raise RuntimeError(reason)
def digest(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def pinned(root,name,sha):
    p=root/name
    ck(p.is_file() and p.resolve(strict=True)==p and digest(p)==sha, 'source/binary receipt mismatch: '+name)
    return p

def require_space(extra):
    ck(shutil.disk_usage('/tmp').free>FLOOR+extra,'/tmp headroom < safety floor + required working bytes')

@contextlib.contextmanager
def session(wrapper, cfg, work, env, release, slot):
    argv=[wrapper,'--config',cfg,'--cwd',work,*(['--new-session'] if slot is None else ['--resume-session',slot]),'server','stdio']
    with tempfile.TemporaryFile(dir=work) as err:
        p=subprocess.Popen(argv,env=env,cwd=work,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,
                           bufsize=0,start_new_session=True)
        buf=b''
        def req(tag, **data):
            nonlocal buf
            # Only one in-flight command on this stdin; check exact acknowledgement.
            cmd=dict(type=tag,id=tag,**data)
            p.stdin.write(json.dumps(cmd).encode()+b'\n')
            limit=time.monotonic()+15; used=0
            while True:
                while b'\n' in buf:
                    line,buf=buf.split(b'\n',1)
                    rec=json.loads(line)
                    if rec.get('type')=='response':
                        ck(rec.get('id')==tag and rec.get('ok') is True,'bad stdio acknowledgement: '+str(rec)[:250])
                        return rec.get('output')
                left=limit-time.monotonic()
                ck(left>0 and select.select([p.stdout],[],[],left)[0], 'stdio timeout: '+tag)
                chunk=os.read(p.stdout.fileno(),65536)
                if not chunk:
                    err.seek(0); raise RuntimeError('stdio exited: '+err.read(1600).decode(errors='replace'))
                used+=len(chunk); ck(used<=2**20,'oversize stdio stream')
                buf+=chunk
        try:
            yield req,p
            req('shutdown')
            ck(p.wait(timeout=5)==0,'nonzero stock shutdown')
        finally:
            try:
                os.killpg(p.pid,signal.SIGKILL) if p.poll() is None else None
            except ProcessLookupError: pass
            p.wait(timeout=5);p.stdin.close();p.stdout.close()

def pair(p, release):
    ck(Path('/proc',str(p.pid),'exe').resolve(strict=True)==release/'proteus','wrong Core physical release')
    workers=set()
    ck(os.getsid(p.pid)==p.pid and os.getpgid(p.pid)==p.pid,'Core did not own its fresh session')
    for proc in Path('/proc').iterdir():
        if not proc.name.isdecimal(): continue
        pid=int(proc.name)
        try:
            # GPID is intentionally different for worker process groups; session
            # membership is checked before reading any executable. Never signal here.
            if pid!=p.pid and os.getsid(pid)==p.pid and (proc/'exe').resolve(strict=True)==release/'bin/proteus-session-storage-module':
                workers.add(pid)
        except (ProcessLookupError,FileNotFoundError,PermissionError): continue
    ck(len(workers)>=1, 'no stock worker child from same physical release')
    return workers

def scenario(s, fixture, release, reference, backend):
    root=s['directory'](fixture.root/('bench-'+backend))
    work=s['directory'](root/'workspace'); cfg=s['directory'](root/'config')/'profile.json'
    env=s['bare_env'](root);env['PROTEUS_HOME']=str(fixture.runtime)
    wrapper=fixture.root/'bin/proteus'
    s['write_profile'](cfg,work,'proteus-session-storage-module',reference,backend)
    conf=json.loads(cfg.read_text());conf['modules'].update(workflow='coding.single_loop',context='simple',policy='allow_all')
    conf['components']['e2d36-local-reference']['exports'].update(workflow={'coding.single_loop':{}},context={'simple':{}},policy={'allow_all':{}})
    cfg.write_text(json.dumps(conf))
    before=digest(cfg)
    slots={}
    def listslots():
        return {p.parent for p in (cfg.parent/'sessions').rglob('session.json')}
    def checkid(slot):
        ck(slot.resolve(strict=True)==slot and re.fullmatch(r'[0-9]{10}',slot.name), 'unexpected slot')
        meta=json.loads((slot/'session.json').read_text());sid=meta['session_id']
        ck(str(uuid.UUID(sid))==sid and meta['workspace_path']==str(work),'unexpected stock identity')
        return sid
    for tag in 'ABC':
        seen=listslots()
        with session(wrapper,cfg,work,env,release,None) as (req,p):
            ck(req('history_summary')['messages']==0,'not a new chat')
            req('send',text='stock-'+tag+'-seed')
            ck(req('history_summary')['messages']==2,'seed missing')
            workers=pair(p,release)
        ck(all(not Path('/proc',str(pid),'exe').exists() for pid in workers),'worker survived stock exit')
        added=listslots()-seen
        ck(len(added)==1,'ambiguous new synthetic slot')
        slot=added.pop(); slots[tag]=(slot,checkid(slot))
    ck(len({sid for _,sid in slots.values()})==3 and len({p.parent for p,_ in slots.values()})==1,'not three siblings')
    for tag,(slot,sid) in slots.items():
        ck(checkid(slot)==sid,'synthetic slot changed')
        with session(wrapper,cfg,work,env,release,slot) as (req,p):
            ck(req('history_summary')['messages']==2,'cold stock seed missing')
            req('send',text='stock-'+tag+'-live-1'); req('send',text='stock-'+tag+'-live-2')
            ck(req('history_summary')['messages']==6,'lost or duplicated a turn')
            pair(p,release)
        with session(wrapper,cfg,work,env,release,slot) as (req,p):
            ck(req('history_summary')['messages']==6 and checkid(slot)==sid,'cold stock count/identity mismatch')
    ck(listslots()=={p for p,_ in slots.values()} and digest(cfg)==before, 'unexpected profile/slot mutation')
    return {'backend':backend,'sessions':3,'counts':[2,6,6],'core_launches':9,'transport':'stdio',
            'ids':{tag:sid for tag,(_,sid) in slots.items()},'transferred':0,'production_admission_verified':False}

def main():
    ck(len(sys.argv) in (1,2) and sys.argv[1:] in ([],['--preflight']), 'usage: installed_stock_stdio.py [--preflight]')
    w=Path(__file__).resolve().parents[1]
    d=Path((w/'pr11e2el-install/temp-root').read_text().strip())
    ck(d.parent==Path('/tmp') and re.fullmatch(r'proteus-e2d47-install\.[A-Za-z0-9]+',d.name) and d.resolve(strict=True)==d,'uncertain installer source')
    ck(all(pinned(d,n,h) for n,h in INSTALL.items()),'installer sources')
    c,st,ref,helper=[pinned(w,*x) for x in (CORE,STORAGE,REFERENCE,HELP)]
    need=c.stat().st_size+st.stat().st_size+16*1024**2
    require_space(need)
    if sys.argv[1:]:
        print('INPUTS_OK: native stock binaries, original installer, offline fixture and profile helper pinned; no product run')
        return
    os.umask(0o077);tempfile.tempdir='/tmp'
    os.environ.clear();os.environ.update(PATH='/usr/bin:/bin',LANG='C',PYTHONDONTWRITEBYTECODE='1')
    s=runpy.run_path(str(helper))
    test=runpy.run_path(str(d/'scripts/test_install_staging.py'))['InstallStagingTests']()
    try:
        test.setUp()
        # Only build commands/unused optional worker installs are substituted. The installed gate
        # runs the real ordinary Core and storage executable; no candidate or fixture manifest.
        target=test.target/'release/proteus';target.unlink();target.symlink_to(c)
        pkg=Path(test.env['PROTEUS_MODULES_SOURCE'])/'package.py'
        with pkg.open('a') as f:
            f.write('\nimport shutil\nshutil.copy2('+repr(str(st))+',b/"proteus-session-storage-module")\n')
        # Override the configured provider source explicitly: never clone or run network tools.
        ck((Path(test.env['PROTEUS_MODULES_SOURCE'])/'Cargo.toml').is_file(),'no synthetic Modules source')
        for name in ('git','curl','wget','ssh'):
            (test.commands/name).write_text('#!/bin/sh\nexit 89\n'); (test.commands/name).chmod(0o755)
        result=test.install();ck(result.returncode==0,'install: '+result.stderr[-900:])
        release=(test.runtime/'current').resolve(strict=True)
        ck(release.parent==test.runtime/'releases' and re.fullmatch(r'[0-9]{8}T[0-9]{6}Z-[0-9]+',release.name),'bad physical release')
        pinned(release,'proteus',CORE[1]);pinned(release,'bin/proteus-session-storage-module',STORAGE[1])
        for backend in ['jsonl','sqlite']:
            require_space(4*1024**2)
            print('ORDINARY_STOCK='+json.dumps(scenario(s,test,release,ref,backend),sort_keys=True),flush=True)
    finally:
        test.doCleanups()
if __name__=='__main__': main()
