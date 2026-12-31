"""Draft URI owner phase. Execute a named stage only on a separate coordinator grant."""
from pathlib import Path
import base64,hashlib,json,os,re,signal,subprocess,sys,time,resource as pyresource
F=Path(__file__).resolve().parent
PLAN=F/'plan.json'
assert PLAN.is_file() and not PLAN.is_symlink()
plan_bytes=PLAN.read_bytes();plan=json.loads(plan_bytes)
plan_sha=hashlib.sha256(plan_bytes).hexdigest()
os.umask(0o077)
def sha(p):
    with Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert len(sys.argv)==5,'build-system|build-counting|bench NATIVE_MANIFEST CPU EXPLICIT_GRANT'
stage=sys.argv[1];mp=Path(sys.argv[2]).resolve();cpu=int(sys.argv[3]);grant=sys.argv[4]
assert stage in ('build-system','build-counting','bench')
assert grant==('exclusive-benchmark-grant' if stage=='bench' else 'exclusive-compiler-grant')
assert cpu in os.sched_getaffinity(0)
OUT=F/'fresh-output'
def resources():
    def avail(p):s=os.statvfs(p);return s.f_bavail*s.f_frsize
    memory=next(int(x.split()[1])*1024 for x in Path('/proc/meminfo').read_text().splitlines() if x.startswith('MemAvailable:'))
    # Respect finite visible cgroup headroom, including a limited parent
    # when the current group itself has memory.max=max (v2, or v1).
    candidates=set()
    for line in Path('/proc/self/cgroup').read_text().splitlines():
        _,controllers,rel=line.split(':',2)
        if not controllers:
            root=Path('/sys/fs/cgroup');names=('memory.max','memory.current')
        elif 'memory' in controllers.split(','):
            root=Path('/sys/fs/cgroup/memory');names=('memory.limit_in_bytes','memory.usage_in_bytes')
        else:continue
        root=root.resolve();cur=(root/rel.lstrip('/')).resolve()
        assert cur.is_relative_to(root),(root,cur)
        # The mount root may itself be the group in a namespaced mount.
        candidates.add((root,*names))
        while cur!=root:
            candidates.add((cur,*names));cur=cur.parent
    for p,limit_name,current_name in candidates:
        limit=p/limit_name;current=p/current_name
        if not limit.exists() or not current.exists():continue
        cap=limit.read_text().strip()
        if cap=='max':continue
        ceiling=int(cap);used=int(current.read_text().strip())
        assert ceiling>=0 and used>=0,(p,ceiling,used)
        memory=min(memory,max(0,ceiling-used))
    return {'workspace':avail(F),'tmp':avail('/tmp'),'memavailable':memory}
def safe(r,name):return all(r[k]>=v*1048576 for k,v in plan[name].items())
def write(p,value,cap=None):
    payload=(json.dumps(value,indent=2,sort_keys=True)+'\n').encode()
    if cap is not None:assert len(payload)<=cap,(p,'aggregate output cap')
    with p.open('xb')as f:f.write(payload)
def source_file(p,digest):
    assert p.is_file() and not p.is_symlink() and sha(p)==digest,p
def check_elf(elf,started_ns):
    assert elf.is_file() and not elf.is_symlink() and os.access(elf,os.X_OK),elf
    st=elf.stat();assert st.st_size>4 and st.st_mtime_ns>=started_ns,elf
    with elf.open('rb')as f:assert f.read(4)==b'\x7fELF'
    return st
def git(base,*a):return subprocess.check_output(['git','-C',base,*a])
def verify():
    for name,digest in plan['sources'].items():source_file(F/name,digest)
    source_file(F.parent/'candidate.patch',plan['candidate_sha256'])
    for name,digest in plan['proof_sources'].items():source_file(F.parent/'source-proof'/name,digest)
    assert mp.is_file() and not mp.is_symlink()
    n=json.loads(mp.read_text());base=n['base']
    assert git(base,'rev-parse','HEAD').decode().strip()==n['head']==plan['head']
    assert not git(base,'diff','--cached','--name-only','HEAD').strip(), 'staged changes'
    assert not git(base,'ls-files','--others','--exclude-standard').strip(), 'untracked source'
    assert hashlib.sha256(git(base,'diff','--binary')).hexdigest()==n['diff']
    assert n['diff'] in plan['base_diffs']
    assert sha(Path(base)/'packages/cli-rs/Cargo.lock')==n['lock_sha256']==plan['lock_sha256']
    for rel,blob in plan['base_sources'].items():
        assert git(base,'hash-object',str(Path(base)/rel)).decode().strip()==blob,rel
    assert set(n['direct'])==set(plan['direct_requirements'])
    for name,requirements in plan['direct_requirements'].items():
        direct=n['direct'][name]
        assert requirements['package'] in direct['package_id']
        assert set(requirements['features'])<=set(direct['features'])
        assert direct['path'] in n['files']
        if 'manifest_rel' in requirements:
            assert Path(direct['manifest_path'])==(Path(base)/requirements['manifest_rel']).resolve()
    assert sha(n['cargo_log'])==n['cargo_log_sha256'] and sha(n['rustc'])==n['rustc_sha256']
    assert n['rustc_version'].startswith('rustc 1.100.1 ') and 'host: x86_64-unknown-linux-gnu' in n['rustc_version']
    assert 'commit-hash: 20ddd01716a87c0fcf06ae4752d85a4abc15bcdf' in n['rustc_version']
    artifact=n['native_artifact'];elf=Path(n['native_A']).resolve();target=Path(n['target_dir']).resolve()
    assert artifact['target']['name']=='all' and 'test' in artifact['target']['kind'] and artifact['profile'].get('test') is True
    assert artifact['fresh'] is False and Path(artifact['executable']).resolve()==elf
    assert Path(artifact['manifest_path']).resolve()==(Path(base)/'packages/cli-rs/crates/tui/Cargo.toml').resolve()
    assert Path(artifact['target']['src_path']).resolve()==(Path(base)/'packages/cli-rs/crates/tui/tests/all/main.rs').resolve()
    assert elf.is_relative_to(target) and elf.stat().st_mtime_ns>=n['native_build_start_ns']
    assert Path(n['cargo_log']).stat().st_mtime_ns>=n['native_build_start_ns']
    assert n['native_A'] in n['files'] and n['files'][n['native_A']]['sha256']==n['native_A_sha256']
    check_elf(elf,n['native_build_start_ns'])
    for p,row in n['files'].items():
        assert Path(p).resolve().is_relative_to(target)
        st=Path(p).stat();assert (st.st_size,st.st_mtime_ns,sha(p))==(row['size'],row['mtime_ns'],row['sha256']),p
    return n
def interrupt(signum,_):raise InterruptedError(f'interrupted: {signum}')
signal.signal(signal.SIGTERM,interrupt);signal.signal(signal.SIGINT,interrupt)
entry=resources();assert safe(entry,'entry_mib'),entry
deadline=time.monotonic_ns()+plan['stage_seconds'][stage]*10**9
n=verify();native_sha=sha(mp)
assert sha(PLAN)==plan_sha and time.monotonic_ns()<deadline and safe(resources(),'early_mib')
def post_verify():
    assert sha(PLAN)==plan_sha and sha(mp)==native_sha
    assert verify()==n, 'source and manifest changed'
    assert time.monotonic_ns()<=deadline and safe(resources(),'post_mib'), 'post verification resource/deadline'
for comm in subprocess.check_output(['ps','-eo','comm='],text=True).splitlines():
    assert comm.strip() not in ('cargo','rustc','cc1','cc1plus','clang','ld.lld','rust-lld','zig','gcc','ld'),comm
def kill_group(p):
    # Popen starts a detached process group; stop all descendants on
    # resource/deadline failure or any exception from the coordinator.
    try:os.killpg(p.pid,signal.SIGKILL)
    except ProcessLookupError:pass
    p.wait()
def cap_benchmark_spool():
    # Benchmark children only redirect their stdout/stderr to regular
    # files. A file size hard limit cannot be used for rustc's ELF output.
    _,hard=pyresource.getrlimit(pyresource.RLIMIT_FSIZE)
    cap=plan['benchmark_spool_file_bytes']
    if hard!=pyresource.RLIM_INFINITY:cap=min(cap,hard)
    pyresource.setrlimit(pyresource.RLIMIT_FSIZE,(cap,cap))
def retire_spool(paths):
    # Only the two generated, private per-invocation files are removed;
    # raw/build receipt has already committed their exact bytes/hashes.
    for p in paths:
        assert p.is_file() and not p.is_symlink(),p
        p.unlink()
def process(argv,timeout,env=None):
    begin=resources();assert safe(begin,'early_mib'),begin
    minimum=begin.copy();start=time.monotonic_ns();started_wall_ns=time.time_ns()
    assert start<deadline, 'stage deadline'
    cap=plan['link_log_bytes'] if stage.startswith('build-') else plan['run_log_bytes']
    stopped=None;p=None;killed=False
    def terminate():
        nonlocal killed
        if p is not None and not killed:
            killed=True;kill_group(p)
    spool=OUT/'spool'
    if not spool.exists():spool.mkdir(mode=0o700)
    assert spool.is_dir() and not spool.is_symlink() and not any(spool.iterdir()),'unretired spool'
    paths=(spool/'stdout',spool/'stderr')
    def sample(a,b):
        nonlocal stopped
        r=resources()
        for k in minimum:minimum[k]=min(minimum[k],r[k])
        now=time.monotonic_ns()
        if not safe(r,'early_mib'):stopped='resource'
        elif now>deadline or now-start>timeout*10**9:stopped='timeout'
        elif os.fstat(a.fileno()).st_size+os.fstat(b.fileno()).st_size>cap:stopped='log_budget'
        return r
    try:
        with paths[0].open('x+b')as a,paths[1].open('x+b')as b:
            p=subprocess.Popen(argv,cwd=F,stdout=a,stderr=b,env=env,start_new_session=True,
                preexec_fn=cap_benchmark_spool if stage=='bench' else None)
            try:
                # Same wait cadence as V1; return promptly when the child exits.
                while True:
                    try:p.wait(timeout=.2);break
                    except subprocess.TimeoutExpired:
                        sample(a,b)
                        if stopped:terminate();break
                end=sample(a,b)
                if stopped or p.returncode!=0:terminate()
            except BaseException:
                terminate();raise
            sizes=[os.fstat(f.fileno()).st_size for f in (a,b)]
            def hashed(f):
                f.seek(0);h=hashlib.file_digest(f,'sha256').hexdigest();f.seek(0)
                return h,f.read(cap)
            ah,stdout=hashed(a);bh,stderr=hashed(b)
        row={'argv':argv,'rc':p.returncode,'stop':stopped,'elapsed_ns':time.monotonic_ns()-start,
          'started_wall_ns':started_wall_ns,
          'stdout_b64':base64.b64encode(stdout).decode(),'stderr_b64':base64.b64encode(stderr).decode(),
          'stdout_sha256':ah,'stderr_sha256':bh,'stdout_bytes':sizes[0],'stderr_bytes':sizes[1],
          'logs_truncated':len(stdout)!=sizes[0] or len(stderr)!=sizes[1],
          'resources_before':begin,'resources_after':end,'minimum_sampled':minimum}
        return row,stdout,end,paths
    except BaseException as failure:
        terminate()
        # On interruption/error retain the capped benchmark files (or
        # guarded build files) even when no raw result row was committed.
        write(spool/'failure.json',{'stage':stage,'argv':argv,'error':repr(failure)[:4096],
            'rc':None if p is None else p.returncode,'started_wall_ns':started_wall_ns,
            'elapsed_ns':time.monotonic_ns()-start,'minimum_sampled':minimum,
            'spool':{x.name:{'bytes':x.stat().st_size,'sha256':sha(x)} for x in paths if x.is_file()}})
        raise
def linked(mode):
    d=OUT/mode;elf=d/'fixture';receipt=d/'complete.json';build=d/'build.json'
    assert d.is_dir() and not d.is_symlink()
    assert receipt.is_file() and not receipt.is_symlink() and build.is_file() and not build.is_symlink()
    raw=receipt.read_bytes();v=json.loads(raw);b=json.loads(build.read_text())
    assert b['rc']==0 and b['stop'] is None and not b['logs_truncated']
    st=check_elf(elf,b['started_wall_ns'])
    identity={'receipt_sha256':hashlib.sha256(raw).hexdigest(),
        'build_sha256':sha(build),'elf_sha256':sha(elf),'bytes':st.st_size,'elf_mtime_ns':st.st_mtime_ns}
    assert v['mode']==mode and v['plan_sha256']==plan_sha and v['native_manifest_sha256']==native_sha and v['rc']==0
    assert all(v[k]==identity[k] for k in ('build_sha256','elf_sha256','bytes','elf_mtime_ns')),mode
    # Counting records the exact System receipt/build/ELF it inherited.
    system_identity=v.get('system_identity')
    assert (system_identity is None)==(mode=='system'),mode
    return elf,identity,system_identity
if stage.startswith('build-'):
    mode=stage.removeprefix('build-')
    system_before=None
    if mode=='system':
        OUT.mkdir(exist_ok=False)
    else:
        system_before=linked('system')
    d=OUT/mode;d.mkdir(exist_ok=False);(d/'tmp').mkdir()
    argv=['taskset','-c',str(cpu),n['rustc'],'--edition=2024','-O','-C','codegen-units=1','-C','strip=debuginfo']
    for name,record in sorted(n['direct'].items()):argv+=['--extern',f"{name}={record['path']}"]
    for p in n['depdirs']:argv+=['-L','dependency='+p]
    if mode=='counting':argv+=['--cfg','count_alloc']
    argv+=['--check-cfg','cfg(count_alloc)',str(F/'main.rs'),'-o',str(d/'fixture')]
    env=dict(os.environ,TMPDIR=str(d/'tmp'),LC_ALL='C',LANG='C',CARGO_BUILD_JOBS='1')
    row,_,end,spool=process(argv,600,env);write(d/'build.json',row)
    assert row['rc']==0 and row['stop'] is None and not row['logs_truncated'] and safe(end,'post_mib'),row['stop']
    elf=d/'fixture';st=check_elf(elf,row['started_wall_ns'])
    post_verify()
    receipt={'mode':mode,'rc':0,'plan_sha256':plan_sha,'native_manifest_sha256':native_sha,
        'elf_sha256':sha(elf),'bytes':st.st_size,'elf_mtime_ns':st.st_mtime_ns,'build_sha256':sha(d/'build.json')}
    if system_before is not None:
        assert linked('system')==system_before,'System link identity changed during Counting link'
        receipt['system_identity']=system_before[1]
    assert time.monotonic_ns()<=deadline and safe(resources(),'post_mib')
    retire_spool(spool)
    write(d/'complete.json',receipt)
    print('LINK_DONE',mode,receipt['elf_sha256'])
    sys.exit(0)
links={m:linked(m) for m in ('system','counting')}
assert links['counting'][2]==links['system'][1],'Counting inherited a different System link'
assert links['counting'][1]['elf_sha256']!=links['system'][1]['elf_sha256']
elfs={m:item[0] for m,item in links.items()};d=OUT/'bench';d.mkdir(exist_ok=False)
raw=(d/'raw.jsonl').open('x');count=0;timing=[];memory=[]
def invoke(mode,kind,arm=None,case=None,label=None,trial=None,position=None):
    global count
    argv=['taskset','-c',str(cpu),str(elfs[mode]),kind]
    if arm is not None:argv+=[arm,case]
    row,stdout,end,spool=process(argv,120)
    row.update({'mode':mode,'kind':kind,'arm':arm,'case':case,'label':label,'trial':trial,'position':position})
    payload=(json.dumps(row,separators=(',',':'))+'\n').encode()
    if os.fstat(raw.fileno()).st_size+len(payload)>plan['benchmark_raw_bytes']:
        write(d/'failure.json',{'reason':'aggregate raw cap','records':count,'mode':mode,'kind':kind,'arm':arm,'case':case,
            'stdout_bytes':row['stdout_bytes'],'stderr_bytes':row['stderr_bytes'],
            'stdout_sha256':row['stdout_sha256'],'stderr_sha256':row['stderr_sha256']})
        raise AssertionError('aggregate raw cap')
    raw.write(payload.decode());raw.flush();count+=1
    assert row['rc']==0 and row['stop'] is None and not row['logs_truncated'] and row['stderr_bytes']==0 and safe(end,'early_mib'),(mode,kind,case,row['stop'])
    value=stdout.decode()
    retire_spool(spool)
    return value
cases=None
for mode in elfs:
    got=json.loads(invoke(mode,'cases'))
    assert got==plan['case_data']
    if cases is None:cases=got
    else:assert cases==got
    parity_lines=invoke(mode,'parity').splitlines()
    assert parity_lines==[f"parity {c['name']}" for c in cases]+[f"PARITY_DONE {plan['cases']}"],mode
def order(trial):return [('A0','A1','B'),('A1','B','A0'),('B','A0','A1')][trial%3]
def arm(label):return 'new' if label=='B' else 'old'
def control(req):return [req[k] for k in ('preview','gate','projection','replaced')]
def identity(row):
    assert re.fullmatch('[0-9a-f]{16}',row['data_hash']) and re.fullmatch('[0-9a-f]{16}',row['result_hash'])
    return (row['data_hash'],row['result_hash'],row['items'])
for case in cases:
    name=case['name'];expected=None;timed_controls=None;checksum=None
    for trial in range(plan['timing_trials']):
        for pos,label in enumerate(order(trial)):
            who=arm(label)
            row=json.loads(invoke('system','bench',who,name,label,trial,pos))
            assert (row['mode'],row['arm'],row['case'],row['reps'])==('bench',who,name,case['reps'])
            assert row['wall_ns']>0 and row['cpu_ns']>0
            ident=identity(row);assert expected is None or expected==ident;expected=ident
            req=row['requests'];assert len(req)==4 and req[0]>0 and req[0]>=req[1]>=req[2] and req[1]>=req[3]
            assert timed_controls is None or timed_controls==req;timed_controls=req
            assert checksum is None or checksum==row['checksum'];checksum=row['checksum']
            timing.append({'case':name,'trial':trial,'position':pos,'label':label,'arm':who,'result':row})
    counts=None;logical=None;per_arm={}
    for mode in elfs:
        for trial in range(plan['memory_trials'][mode]):
            for pos,label in enumerate(order(trial)):
                who=arm(label)
                row=json.loads(invoke(mode,'memory',who,name,label,trial,pos))
                assert (row['mode'],row['arm'],row['case'])==('memory',who,name)
                assert identity(row)==expected
                req=row['requests'];ctrl=control(req)
                assert counts is None or counts==ctrl;counts=ctrl
                assert [x*case['reps'] for x in ctrl]==timed_controls
                assert len(row['during'])==req['gate'] and len(row['after'])==req['preview']
                assert all(len(x[1])==5 for x in row['during']) and all(len(x)==5 for x in row['after'])
                assert all(len(row[k])==5 for k in ('baseline','retained','release'))
                assert req['uri_requests']+req['reused_uris']==req['items']
                if who=='old':assert req['reused_uris']==0 and req['reused_uri_bytes']==0
                payload=req['uri_requested_bytes']+req['reused_uri_bytes']
                assert logical is None or logical==(req['items'],payload);logical=(req['items'],payload)
                assert who not in per_arm or per_arm[who]==req;per_arm[who]=req
                memory_row={'case':name,'mode':mode,'trial':trial,'position':pos,'label':label,'arm':who,'result':row}
                if mode=='counting':
                    assert row['retained'][1]>=row['retained'][0]
                    assert row['retained'][2]>=req['uri_requests'] and row['retained'][3]>=req['uri_requested_bytes']
                else:
                    # Linux VmHWM is an approximate RSS counter, not a
                    # guaranteed monotonic exact peak. Retain every raw
                    # observation (including decreases) and report its
                    # sampled maximum and downward transitions separately.
                    indices=[at for at,_ in row['during']]
                    assert all(type(at)is int and 0<=at<len(row['after']) for at in indices)
                    assert indices==sorted(set(indices))
                    during=dict(row['during'])
                    samples=[row['baseline']]
                    for at,after in enumerate(row['after']):
                        if at in during:samples.append(during[at])
                        samples.append(after)
                    samples.extend((row['retained'],row['release']))
                    assert all(len(v)==5 and all(type(x)is int and x>=0 for x in v)and v[2:]==[0,0,0] for v in samples)
                    hwm=[v[1]for v in samples];delta=[b-a for a,b in zip(hwm,hwm[1:])]
                    memory_row['vmhwm_observed']={'samples':len(hwm),'observed_max_kib':max(hwm),
                        'downward_steps':sum(x<0 for x in delta),'min_delta_kib':min(delta,default=0)}
                memory.append(memory_row)
    if name=='append_10_2m':
        assert (per_arm['old']['uri_requests'],per_arm['new']['uri_requests'],per_arm['new']['reused_uris'])==(55,10,45)
    print('CASE_DONE',name,flush=True)
raw.close()
assert len(timing)==plan['timing_runs'] and len(memory)==plan['memory_runs']
assert count==plan['timing_runs']+plan['memory_runs']+plan['parity_and_case_runs']
write(d/'timing.json',timing,plan['benchmark_summary_file_bytes'])
write(d/'memory.json',memory,plan['benchmark_summary_file_bytes'])
assert not any((OUT/'spool').iterdir()),'unretired spool'
assert safe(resources(),'post_mib')
post_verify()
assert all(linked(m)==item for m,item in links.items()),'link identity changed during benchmark'
assert time.monotonic_ns()<=deadline and safe(resources(),'post_mib')
write(d/'complete.json',{'plan_sha256':plan_sha,'native_manifest_sha256':native_sha,
 'elf_sha256':{m:item[1]['elf_sha256'] for m,item in links.items()},
 'link_identities':{m:item[1] for m,item in links.items()},'cpu':cpu,'records':count,
 'raw_sha256':sha(d/'raw.jsonl'),'timing_sha256':sha(d/'timing.json'),'memory_sha256':sha(d/'memory.json')})
print('BENCH_DONE',count,sha(d/'complete.json'))
