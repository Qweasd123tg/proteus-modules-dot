"""One hosted runner: exact common TUI native A, then three serial phase gates."""
from pathlib import Path
import hashlib,json,os,platform,selectors,shutil,subprocess,sys,time
from materialize import BASE,STAGES,materialize,clean
from native_guard import MIB,ENTRY,EARLY,POST,resources,safe,preflight,tracked_command,sha,write_json

BUNDLE=Path(__file__).resolve().parent
REPO='https://github.com/Proteus-harness/Proteus-tui.git'
ZIP='opentui-native-v0.9.15-linux-x64.zip'
ZIP_SHA='76a4dfc0ff2bd877e1e821a91843da6c4c5ee4d3b40adc3b626f7750d321c3b0'
RUST_COMMIT='20ddd01716a87c0fcf06ae4752d85a4abc15bcdf'
RUST_SHA='4b5fa0c9e8728ad557ac46724cfeee63b8e5849dd3c3e93f9f21ff32967730df'
CARGO_SHA='f5feea24962b670205ff7e8d9d465e4a2444f8e5b741beb063d3060d09c40f7f'
PACKAGES=('build-essential','binutils','pkg-config','libfreetype-dev','libpng-dev','libbz2-dev',
          'zlib1g-dev','libbrotli-dev','fontconfig','fonts-dejavu-core')
PHASE_LOG_CAP=8*MIB
# Only public network provisioning commands receive these environment values.
# Offline compile, fixture and local Git/phase proof children never see them.
NETWORK_KEYS=('SSL_CERT_FILE','SSL_CERT_DIR','HTTP_PROXY','HTTPS_PROXY','NO_PROXY',
              'http_proxy','https_proxy','no_proxy')
COLLECT=('system/build.json','system/complete.json','counting/build.json','counting/complete.json',
         'bench/raw.jsonl','bench/timing.json','bench/memory.json','bench/memory-repeat.json',
         'bench/complete.json','bench/failure.json','spool/failure.json','spool/stdout','spool/stderr')

def bundle_identity():
    m=BUNDLE/'bundle-manifest.json';data=json.loads(m.read_text())
    assert data['base']==BASE
    workflow=BUNDLE.parent.parent/'.github/workflows/tui-ce0f-common-native-a-20270101-v1-1.yml'
    assert workflow.is_file() and sha(workflow)==data['workflow_sha256']
    paths={p.relative_to(BUNDLE).as_posix():sha(p)for p in BUNDLE.rglob('*')if p.is_file() and p!=m}
    assert paths==data['files'],('bundle file identity',paths.keys(),data['files'].keys())
    return {'manifest_sha256':sha(m),'files':paths}

def copy_reports(phase,dst):
    outputs=phase/'fresh-output';rows={};failed=False
    for rel in COLLECT:
        p=outputs/rel
        if not p.exists():continue
        assert p.is_file()and not p.is_symlink(),p
        size=p.stat().st_size;digest=sha(p)
        item={'bytes':size,'sha256':digest,'copied':False}
        if size<=64*MIB:
            q=dst/'results'/rel;q.parent.mkdir(parents=True,exist_ok=True)
            with p.open('rb')as a,q.open('xb')as b:shutil.copyfileobj(a,b)
            assert q.stat().st_size==size and sha(q)==digest
            item['copied']=True
        else:failed=True
        rows[rel]=item
    write_json(dst/'collection.json',rows)
    return not failed

def phase_command(label,argv,phase,env,workspace,dst):
    # The sealed phase guard itself owns its detached subprocesses and
    # enforces its stage/dependency/resource/deadline gates. Drain its two
    # output streams without blocking it; retain at most an explicit prefix
    # per stream and hash/count the full stream. Truncation is a failed
    # evidence gate, never a reason to abandon a live detached child.
    start=time.monotonic_ns();first=resources(workspace);minimum=first.copy()
    d=dst/label;d.mkdir();a=d/'stdout.txt';b=d/'stderr.txt'
    print('PHASE_START',dst.name,label,first,flush=True)
    last_beat=start
    with a.open('xb')as out,b.open('xb')as err,selectors.DefaultSelector()as sel:
        p=subprocess.Popen([str(x)for x in argv],cwd=phase,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        streams={}
        for pipe,stored in [(p.stdout,out),(p.stderr,err)]:
            assert pipe is not None
            meta={'pipe':pipe,'stored':stored,'hash':hashlib.sha256(),'bytes':0,'stored_bytes':0}
            streams[stored.name]=meta
            sel.register(pipe,selectors.EVENT_READ,meta)
        while sel.get_map() or p.poll()is None:
            if sel.get_map():
                for key,_ in sel.select(timeout=1):
                    meta=key.data
                    block=os.read(key.fileobj.fileno(),65536)
                    if not block:
                        sel.unregister(key.fileobj);key.fileobj.close();continue
                    meta['hash'].update(block);meta['bytes']+=len(block)
                    keep=min(len(block),PHASE_LOG_CAP-meta['stored_bytes'])
                    if keep:
                        meta['stored'].write(block[:keep]);meta['stored_bytes']+=keep
            else:time.sleep(.5)
            now=time.monotonic_ns()
            if now-last_beat>=30*10**9:
                last_beat=now;current=resources(workspace)
                for k in minimum:minimum[k]=min(minimum[k],current[k])
                print('PHASE_HEARTBEAT',dst.name,label,round((now-start)/1e9,2),current,minimum,flush=True)
        rc=p.wait()
        for meta in streams.values():meta['stored'].flush()
    end=resources(workspace)
    for k in minimum:minimum[k]=min(minimum[k],end[k])
    logs={}
    for path,meta in streams.items():
        path=Path(path)
        assert path.stat().st_size==meta['stored_bytes']<=PHASE_LOG_CAP
        logs[path.name]={'bytes':meta['bytes'],'sha256':meta['hash'].hexdigest(),
                         'stored_bytes':meta['stored_bytes'],'stored_sha256':sha(path),
                         'truncated':meta['stored_bytes']!=meta['bytes']}
    truncated=any(v['truncated']for v in logs.values())
    evidence_rc=rc if rc else (125 if truncated else 0)
    result={'argv':[str(x)for x in argv],'rc':rc,'evidence_rc':evidence_rc,'logs_truncated':truncated,
            'log_prefix_cap':PHASE_LOG_CAP,'elapsed_ns':time.monotonic_ns()-start,
            'resources_before':first,'resources_after':end,'minimum_sampled':minimum,'logs':logs}
    write_json(d/'receipt.json',result)
    print('PHASE_DONE',dst.name,label,rc,'evidence',evidence_rc,flush=True)
    return evidence_rc

def main(run,report):
    assert platform.system()=='Linux' and platform.machine()=='x86_64'
    assert report.is_dir()and not any(report.iterdir())
    run.mkdir(exist_ok=False)
    deadline=time.monotonic_ns()+325*60*10**9  # leave upload/report time before the hosted job cap
    reports={'base':BASE,'phase_status':{},'scope':'native A no-run + source-linked phases only'}
    # Do not pass GitHub action runtime, token, secret, runner metadata,
    # foreign wrappers or arbitrary environment through to child tools.
    # Network credentials, if present in a proxy URL, are scoped only to
    # explicit public provisioning commands and never reported.
    assert os.environ.get('PATH')
    env={'PATH':os.environ['PATH']}
    network_env={k:os.environ[k]for k in NETWORK_KEYS if k in os.environ}
    src=run/'source';target=run/'target';cargo_home=run/'cargo-home';rustup_home=run/'rustup-home'
    home=run/'home';cache=run/'cache';incoming=run/'incoming';opentui=run/'opentui';tmp=run/'tmp'
    for path in (cargo_home,rustup_home,home,cache,incoming,tmp):path.mkdir()
    env.update({'CARGO_HOME':str(cargo_home),'RUSTUP_HOME':str(rustup_home),'CARGO_TARGET_DIR':str(target),
                'HOME':str(home),'XDG_CACHE_HOME':str(cache),'TMPDIR':str(tmp),'CARGO_BUILD_JOBS':'1','CARGO_INCREMENTAL':'0',
                'CARGO_PROFILE_DEV_DEBUG':'0','CARGO_PROFILE_TEST_DEBUG':'0','RUST_TEST_THREADS':'1',
                'RUSTUP_TOOLCHAIN':'1.100.1','CARGO_NET_RETRY':'0','CARGO_HTTP_TIMEOUT':'60',
                'CARGO_NET_GIT_FETCH_WITH_CLI':'true','GIT_TERMINAL_PROMPT':'0','GIT_CONFIG_NOSYSTEM':'1',
                'GIT_CONFIG_GLOBAL':'/dev/null','PYTHONDONTWRITEBYTECODE':'1','LC_ALL':'C','LANG':'C','TZ':'UTC'})
    def command(label,argv,cwd=run,seconds=300,network=False,**kwargs):
        child_env={**env,**network_env}if network else env
        return tracked_command(label,argv,cwd,child_env,run,report,seconds,**kwargs)
    def output(label):
        return (report/label/'stdout.txt').read_text()
    def remote(label):
        command(label,['git','-c','credential.helper=','ls-remote','--heads',REPO,'refs/heads/proteus'],seconds=120,network=True)
        assert output(label).strip().split()==[BASE,'refs/heads/proteus'],'remote TUI head changed'
    try:
        write_json(report/'bundle.json',bundle_identity())
        reports['initial_resources']=preflight(run)
        missing=[]
        for pkg in PACKAGES:
            q=subprocess.run(['dpkg-query','-W','-f=${Status}',pkg],env=env,text=True,capture_output=True)
            if q.returncode or q.stdout!='install ok installed':missing.append(pkg)
        if missing:
            command('apt-update',['sudo','-n','timeout','--kill-after=10s','240s','apt-get','update'],seconds=270,network=True)
            command('apt-install',['sudo','-n','env','DEBIAN_FRONTEND=noninteractive','timeout','--kill-after=10s','300s',
                                   'apt-get','install','--no-install-recommends','-y',*missing],seconds=330,network=True)
        command('host-packages',['dpkg-query','-W','-f=${Package}\t${Version}\t${Architecture}\n',*PACKAGES])
        command('freetype-version',['pkg-config','--modversion','freetype2'])
        command('freetype-flags',['pkg-config','--cflags','--libs','freetype2'])
        assert '-lfreetype' in output('freetype-flags')
        command('font',['fc-match','-f','%{family}\n%{file}\n','DejaVu Sans Mono'])
        assert 'DejaVu Sans Mono' in output('font')
        command('host-uname',['uname','-a']);command('host-cc',['cc','--version']);command('host-python',[sys.executable,'--version'])
        preflight(run)
        rustup=shutil.which('rustup');assert rustup
        # The previous hosted attempt installed the exact toolchain, then
        # failed trying to self-update rustup under the private CARGO_HOME.
        # Verify this runner's official CLI supports the explicit opt-out.
        command('rustup-version',[rustup,'--version'])
        command('rust-install-help',[rustup,'toolchain','install','--help'])
        assert '--no-self-update' in output('rust-install-help'),'runner rustup lacks the explicit self-update opt-out'
        command('rust-install',[rustup,'toolchain','install','1.100.1','--profile','minimal','--no-self-update'],
                seconds=600,network=True)
        command('rustc-path',[rustup,'which','--toolchain','1.100.1','rustc'])
        command('cargo-path',[rustup,'which','--toolchain','1.100.1','cargo'])
        rustc=Path(output('rustc-path').strip()).resolve();cargo=Path(output('cargo-path').strip()).resolve()
        assert rustc.is_relative_to(rustup_home)and cargo.is_relative_to(rustup_home)
        assert sha(rustc)==RUST_SHA and sha(cargo)==CARGO_SHA
        env.update({'PATH':str(rustc.parent)+os.pathsep+env['PATH'],'RUSTC':str(rustc)})
        command('rustc-version',[rustc,'-vV']);command('cargo-version',[cargo,'-vV'])
        version=output('rustc-version')
        assert version.startswith('rustc 1.100.1 ')and f'commit-hash: {RUST_COMMIT}'in version and 'host: x86_64-unknown-linux-gnu'in version
        reports['rustc_sha256']=sha(rustc);reports['cargo_sha256']=sha(cargo)
        remote('remote-before')
        src.mkdir()
        command('source-init',['git','init','-q'],cwd=src)
        command('source-fetch',['git','-c','credential.helper=','fetch','--no-tags','--depth=1',REPO,BASE],cwd=src,seconds=600,network=True)
        command('source-checkout',['git','checkout','--detach','FETCH_HEAD'],cwd=src,seconds=120)
        clean(src);cli=src/'packages/cli-rs'
        for name,blob in [('AGENTS.md','e70a46b3e8907b472a6594868efb447192146d12'),
                          ('Cargo.toml','1ab635c66422a2c434967a25292ae69d807a3d1b'),
                          ('Cargo.lock','46fdecb3d006924ea0fcb45959d1f5a05b46bff5'),
                          ('rust-toolchain.toml','19508cc1e4a8316d3823a11be8cf4f742d4842a2'),
                          ('script/opentui_native.py','882db34dc2e32045da7b3dadb2505fcc2fa4f4a9')]:
            actual=subprocess.check_output(['git','-C',str(src),'hash-object',str(cli/name)],env=env,text=True).strip()
            assert actual==blob,(name,actual,blob)
        # Rebuild each small private proof from the same untouched checkout.
        stages=materialize(src,BUNDLE/'inputs',run/'stages',report/'materialized.json')
        clean(src)
        archive=incoming/ZIP
        command('opentui-download',['curl','--fail','--location','--proto','=https','--max-time','300',
                                    '--max-filesize',str(128*MIB),'--output',archive,
                                    'https://github.com/anomalyco/opentui/releases/download/v0.9.15/'+ZIP],seconds=330,network=True)
        assert sha(archive)==ZIP_SHA
        command('opentui-install',[sys.executable,'-B','script/opentui_native.py','--target','x86_64-unknown-linux-gnu',
                                   '--archive',archive,'--offline','--dest',opentui],cwd=cli,seconds=300)
        env['OPENTUI_LIB_DIR']=str(opentui)
        reports['opentui_zip_sha256']=sha(archive)
        reports['opentui_files']={p.relative_to(opentui).as_posix():{'bytes':p.stat().st_size,'sha256':sha(p)}
                                  for p in sorted(opentui.rglob('*'))if p.is_file()}
        clean(src);preflight(run)
        env['CARGO_TARGET_DIR']=str(run/'fetch-target')
        command('cargo-fetch',[cargo,'fetch','--locked','--target','x86_64-unknown-linux-gnu'],cwd=cli,seconds=1800,network=True)
        env['CARGO_TARGET_DIR']=str(target)
        clean(src);preflight(run);assert not target.exists(),'native target not fresh'
        env['CARGO_NET_OFFLINE']='true'
        receipt=command('native-A',[cargo,'test','-p','opencode-tui','--test','all','--no-run','--locked','--offline',
                                    '--message-format=json-render-diagnostics'],cwd=cli,seconds=5400,
                        artifact_log=True,stdout_cap=64*MIB,stderr_cap=32*MIB,entry_floor=ENTRY,post_floor=POST)
        clean(src)
        start=receipt['started_wall_ns'];log=report/'native-A/cargo.jsonl'
        (report/'native-A/build-start-ns').write_text(str(start)+'\n')
        native=[]
        for line in log.read_text().splitlines():
            try:e=json.loads(line)
            except ValueError:continue
            if e.get('reason')=='compiler-artifact'and e['target']['name']=='all'and 'test'in e['target']['kind']and e['profile'].get('test')is True and Path(e['manifest_path']).resolve()==(cli/'crates/tui/Cargo.toml').resolve() and e.get('executable'):
                native.append(e)
        assert len(native)==1 and native[0]['fresh']is False
        art=native[0];elf=Path(art['executable']).resolve()
        assert elf.is_relative_to(target)and elf.stat().st_mtime_ns>=start
        assert Path(art['target']['src_path']).resolve()==(cli/'crates/tui/tests/all/main.rs').resolve()
        with elf.open('rb')as f:assert f.read(4)==b'\x7fELF'
        native_identity={'artifact':art,'elf_sha256':sha(elf),'elf_bytes':elf.stat().st_size,
                         'elf_mtime_ns':elf.stat().st_mtime_ns,'cargo_log_sha256':sha(log),'start_ns':start}
        write_json(report/'native-A/identity.json',native_identity)
        reports['native_A']=native_identity
        command('native-ldd',['ldd',elf],seconds=120)
        assert 'not found'not in output('native-ldd')
        command('native-list',[elf,'--list'],seconds=120)
        # No native tests run. A is retained and bound once for every phase.
        cpu=min(os.sched_getaffinity(0));reports['benchmark_cpu']=cpu
        for name,spec in STAGES.items():
            # Reserve the full sealed phase budget (two 600s links, 3600s
            # bench, binder/hash/log margin) instead of risking job kill.
            if time.monotonic_ns()+5400*10**9>deadline:
                reports['remaining_blocker']='hosted deadline reserve before '+name
                break
            dest=report/('phase-'+name);dest.mkdir()
            phase=Path(stages[name]['phase'])
            manifest=dest/'native-A-manifest.json'
            record={'plan_sha256':spec['plan'],'candidate_sha256':spec['candidate'],'stages':{}}
            reports['phase_status'][name]=record
            try:
                clean(src)
                # Fail closed before another lane if native A has changed.
                assert sha(elf)==native_identity['elf_sha256']and sha(log)==native_identity['cargo_log_sha256']
                binder=['timeout','--kill-after=10s','600s',sys.executable,'-B',phase/'native_manifest.py',src,log,rustc,manifest,target,str(start)]
                rc=phase_command('bind',binder,phase,env,run,dest);record['stages']['bind']=rc
                assert rc==0
                native=json.loads(manifest.read_text())
                assert native['native_A_sha256']==native_identity['elf_sha256'] and native['native_A']==str(elf)
                record['native_manifest_sha256']=sha(manifest)
                for stage,grant in [('build-system','exclusive-compiler-grant'),('build-counting','exclusive-compiler-grant'),('bench','exclusive-benchmark-grant')]:
                    rc=phase_command(stage,[sys.executable,'-B',phase/'guard.py',stage,manifest,str(cpu),grant],phase,env,run,dest)
                    record['stages'][stage]=rc
                    assert rc==0,(name,stage,rc)
                record['complete_sha256']=sha(phase/'fresh-output/bench/complete.json')
                record['status']='phase finished; acceptance not decided'
            except Exception as e:
                record['status']='phase gate failed';record['error']=repr(e)[:2048]
                print('PHASE_FAILED',name,record['error'],flush=True)
            finally:
                if not copy_reports(phase,dest):record['status']='phase report oversize; incomplete evidence'
                clean(src)
                assert sha(elf)==native_identity['elf_sha256']and sha(log)==native_identity['cargo_log_sha256']
                write_json(dest/'status.json',record)
            if not safe(resources(run),POST):
                reports['remaining_blocker']='resource floor after '+name
                break
        remote('remote-after')
        clean(src)
        assert sha(elf)==native_identity['elf_sha256']and sha(log)==native_identity['cargo_log_sha256']
        assert all(reports['phase_status'].get(name,{}).get('status')=='phase finished; acceptance not decided'for name in STAGES),'one or more phases did not finish'
        reports['result']='all three phase runners finished; no native B or acceptance'
    except BaseException as e:
        reports['result']='failed/incomplete';reports['error']=repr(e)[:2048]
        raise
    finally:
        reports['final_resources']=resources(run)
        # Report-only collection: no sources, ELF, Cargo cache, target or
        # downloaded archives. Include hashes of every collected report.
        reports['report_files']={p.relative_to(report).as_posix():{'bytes':p.stat().st_size,'sha256':sha(p)}
                                 for p in sorted(report.rglob('*'))if p.is_file()}
        write_json(report/'summary.json',reports)
        print('HOSTED_SUMMARY',reports.get('result'),sha(report/'summary.json'),flush=True)

if __name__=='__main__':
    assert len(sys.argv)==3,'RUN REPORT'
    main(*(Path(p).resolve()for p in sys.argv[1:]))
