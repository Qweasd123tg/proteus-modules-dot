"""No-run plan. Execute a named stage only on a separate coordinator grant."""
from pathlib import Path
import base64,hashlib,json,os,re,signal,subprocess,sys,time,tempfile
F=Path(__file__).resolve().parent
PLAN=F/'plan.json'
plan=json.loads(PLAN.read_text())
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
    # Respect finite cgroup v2 memory when visible; retain host fallback.
    try:
        group=next(x.split(':',2)[2] for x in Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
        cgroup=Path('/sys/fs/cgroup')/group.lstrip('/')
        limit=(cgroup/'memory.max').read_text().strip()
        if limit!='max':memory=min(memory,max(0,int(limit)-int((cgroup/'memory.current').read_text())))
    except (OSError,StopIteration,ValueError):pass
    return {'workspace':avail(F),'tmp':avail('/tmp'),'memavailable':memory}
def safe(r,name):return all(r[k]>=v*1048576 for k,v in plan[name].items())
def write(p,value):
    with p.open('x')as f:json.dump(value,f,indent=2,sort_keys=True);f.write('\n')
def git(base,*a):return subprocess.check_output(['git','-C',base,*a])
def verify():
    for name,digest in plan['sources'].items():assert sha(F/name)==digest,name
    assert sha(F.parent/'candidate.patch')==plan['candidate_sha256']
    for name,digest in plan['proof_sources'].items():assert sha(F.parent.parent/'source-proof'/name)==digest,name
    n=json.loads(mp.read_text());base=n['base']
    assert git(base,'rev-parse','HEAD').decode().strip()==n['head']==plan['head']
    assert not git(base,'diff','--cached','--name-only','HEAD').strip(), 'staged changes'
    assert not git(base,'ls-files','--others','--exclude-standard').strip(), 'untracked source'
    assert hashlib.sha256(git(base,'diff','--binary')).hexdigest()==n['diff']
    assert n['diff'] in plan['base_diffs']
    assert sha(Path(base)/'packages/cli-rs/Cargo.lock')==n['lock_sha256']==plan['lock_sha256']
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
    with elf.open('rb') as f:assert f.read(4)==b'\x7fELF'
    for p,row in n['files'].items():
        assert Path(p).resolve().is_relative_to(target)
        st=Path(p).stat();assert (st.st_size,st.st_mtime_ns,sha(p))==(row['size'],row['mtime_ns'],row['sha256']),p
    return n
entry=resources();assert safe(entry,'entry_mib'),entry
n=verify();plan_sha=sha(PLAN);native_sha=sha(mp)
deadline=time.monotonic_ns()+plan['stage_seconds'][stage]*10**9
def post_verify():
    assert sha(PLAN)==plan_sha and sha(mp)==native_sha
    assert verify()==n, 'source and manifest changed'
    assert time.monotonic_ns()<=deadline and safe(resources(),'post_mib'), 'post verification resource/deadline'
for comm in subprocess.check_output(['ps','-eo','comm='],text=True).splitlines():
    assert comm.strip() not in ('cargo','rustc','cc1','cc1plus','clang','ld.lld','rust-lld','zig','gcc','ld'),comm
def process(argv,timeout,env=None):
    begin=resources();assert safe(begin,'early_mib'),begin
    minimum=begin.copy();start=time.monotonic_ns()
    assert start<deadline, 'stage deadline'
    cap=plan['link_log_bytes'] if stage.startswith('build-') else plan['run_log_bytes']
    stopped=None
    # Spool to private temporary files instead of unbounded pipe buffers.
    with tempfile.TemporaryFile(dir=OUT) as a,tempfile.TemporaryFile(dir=OUT) as b:
        p=subprocess.Popen(argv,cwd=F,stdout=a,stderr=b,env=env,start_new_session=True)
        # Preserve original 200ms guard cadence; short child processes
        # finish without an extra live /proc sample during their timing.
        while True:
            try:
                p.wait(timeout=.2);break
            except subprocess.TimeoutExpired:
                r=resources()
                for k in minimum:minimum[k]=min(minimum[k],r[k])
                now=time.monotonic_ns()
                if not safe(r,'early_mib'):stopped='resource'
                elif now>deadline or now-start>timeout*10**9:stopped='timeout'
                elif os.fstat(a.fileno()).st_size+os.fstat(b.fileno()).st_size>cap:stopped='log_budget'
                if stopped:
                    try:os.killpg(p.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    p.wait();break
        end=resources()
        for k in minimum:minimum[k]=min(minimum[k],end[k])
        sizes=[os.fstat(f.fileno()).st_size for f in (a,b)]
        if not stopped and sum(sizes)>cap:stopped='log_budget'
        if not stopped and not safe(end,'early_mib'):stopped='resource'
        if not stopped and time.monotonic_ns()>deadline:stopped='timeout'
        def hashed(f):
            f.seek(0);h=hashlib.file_digest(f,'sha256').hexdigest();f.seek(0)
            return h,f.read(cap)
        ah,stdout=hashed(a);bh,stderr=hashed(b)
    row={'argv':argv,'rc':p.returncode,'stop':stopped,'elapsed_ns':time.monotonic_ns()-start,
      'stdout_b64':base64.b64encode(stdout).decode(),'stderr_b64':base64.b64encode(stderr).decode(),
      'stdout_sha256':ah,'stderr_sha256':bh,'stdout_bytes':sizes[0],'stderr_bytes':sizes[1],
      'logs_truncated':len(stdout)!=sizes[0] or len(stderr)!=sizes[1],
      'resources_before':begin,'resources_after':end,'minimum_sampled':minimum}
    return row,stdout,end
def linked(mode):
    d=OUT/mode;elf=d/'fixture';receipt=d/'complete.json';build=d/'build.json'
    raw=receipt.read_bytes();v=json.loads(raw)
    identity={'receipt_sha256':hashlib.sha256(raw).hexdigest(),
        'build_sha256':sha(build),'elf_sha256':sha(elf),'bytes':elf.stat().st_size}
    assert v['mode']==mode and v['plan_sha256']==plan_sha and v['native_manifest_sha256']==native_sha and v['rc']==0
    assert all(v[k]==identity[k] for k in ('build_sha256','elf_sha256','bytes')),mode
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
    argv=['taskset','-c',str(cpu),n['rustc'],'--edition=2024','-O','-C','codegen-units=1','-C','strip=debuginfo',
          '--extern',f"opencode_api_types={n['api_types']}",'--extern',f"libc={n['libc']}"]
    for p in n['depdirs']:argv+=['-L','dependency='+p]
    if mode=='counting':argv+=['--cfg','count_alloc']
    argv+=['--check-cfg','cfg(count_alloc)',str(F/'main.rs'),'-o',str(d/'fixture')]
    env=dict(os.environ,TMPDIR=str(d/'tmp'),LC_ALL='C',LANG='C',CARGO_BUILD_JOBS='1')
    row,_,end=process(argv,600,env);write(d/'build.json',row)
    assert row['rc']==0 and row['stop'] is None and not row['logs_truncated'] and safe(end,'post_mib') and (d/'fixture').is_file(),row['stop']
    post_verify()
    receipt={'mode':mode,'rc':0,'plan_sha256':plan_sha,'native_manifest_sha256':native_sha,
        'elf_sha256':sha(d/'fixture'),'bytes':(d/'fixture').stat().st_size,'build_sha256':sha(d/'build.json')}
    if system_before is not None:
        assert linked('system')==system_before,'System link identity changed during Counting link'
        receipt['system_identity']=system_before[1]
    assert time.monotonic_ns()<=deadline and safe(resources(),'post_mib')
    write(d/'complete.json',receipt)
    print('LINK_DONE',mode,receipt['elf_sha256'])
    sys.exit(0)
links={m:linked(m) for m in ('system','counting')}
assert links['counting'][2]==links['system'][1],'Counting inherited a different System link'
elfs={m:item[0] for m,item in links.items()};d=OUT/'bench';d.mkdir(exist_ok=False)
raw=(d/'raw.jsonl').open('x');count=0;timing=[];memory=[];memory_repeat=[];memory_expected={}
def invoke(mode,kind,arm=None,case=None,label=None,trial=None,position=None):
    global count
    argv=['taskset','-c',str(cpu),str(elfs[mode]),kind]
    if arm is not None:argv+=[arm,case]
    row,stdout,end=process(argv,120)
    row.update({'mode':mode,'kind':kind,'arm':arm,'case':case,'label':label,'trial':trial,'position':position})
    raw.write(json.dumps(row,separators=(',',':'))+'\n');raw.flush();count+=1
    assert row['rc']==0 and row['stop'] is None and not row['logs_truncated'] and safe(end,'early_mib'),(mode,kind,case,row['stop'])
    return stdout.decode()
cases=None
for mode in elfs:
    got=[line.split() for line in invoke(mode,'cases').splitlines()]
    assert len(got)==plan['cases'] and len({r[0] for r in got})==len(got) and all(len(r)==4 for r in got)
    if cases is None:cases=got
    else:assert cases==got
    assert invoke(mode,'parity').splitlines()[-1]==f"PARITY_DONE {plan['cases']}"
for name,num,size,reps in cases:
    expected=None
    for mode in elfs:
        for arm in ('old','new'):
            out=invoke(mode,'memory',arm,name).strip().split(maxsplit=6)
            assert out[:3]==['memory',arm,name]
            result=tuple(out[3:6]);assert expected is None or expected==result;expected=result
            samples=re.findall(r'\[[^\]]+\]',out[6]);assert len(samples)==4
            memory.append({'case':name,'mode':mode,'arm':arm,'result':result,'samples':[json.loads(x) for x in samples]})
    memory_expected[name]=expected
    expected=None
    for trial in range(9):
        order=[('A0','A1','B'),('A1','B','A0'),('B','A0','A1')][trial%3]
        for pos,label in enumerate(order):
            arm='new' if label=='B' else 'old'
            out=invoke('system','bench',arm,name,label,trial,pos).strip().split()
            assert len(out)==12 and out[:6]==['bench',arm,name,num,size,reps],out
            result=tuple(out[8:12]);assert expected is None or expected==result;expected=result
            timing.append({'case':name,'trial':trial,'position':pos,'label':label,'wall_ns':int(out[6]),'cpu_ns':int(out[7]),'result':result})
    print('CASE_DONE',name,flush=True)
# Predeclared fresh System memory repetitions, same balanced orientation.
assert len(set(plan['memory_repeat_cases']))==len(plan['memory_repeat_cases'])
for name in plan['memory_repeat_cases']:
    assert name in memory_expected
    for trial in range(9):
        order=[('A0','A1','B'),('A1','B','A0'),('B','A0','A1')][trial%3]
        for pos,label in enumerate(order):
            arm='new' if label=='B' else 'old'
            out=invoke('system','memory',arm,name,label,trial,pos).strip().split(maxsplit=6)
            assert out[:3]==['memory',arm,name]
            result=tuple(out[3:6]);assert result==memory_expected[name]
            samples=re.findall(r'\[[^\]]+\]',out[6]);assert len(samples)==4
            memory_repeat.append({'case':name,'trial':trial,'position':pos,'label':label,'arm':arm,
                'result':result,'samples':[json.loads(x) for x in samples]})
    print('MEMORY_REPEAT_DONE',name,flush=True)
raw.close()
assert len(timing)==plan['timing_runs'] and len(memory)==plan['memory_runs']
assert len(memory_repeat)==plan['memory_repeat_runs']
assert count==plan['timing_runs']+plan['memory_runs']+plan['memory_repeat_runs']+plan['parity_and_case_runs']
write(d/'timing.json',timing);write(d/'memory.json',memory);write(d/'memory-repeat.json',memory_repeat)
assert safe(resources(),'post_mib')
post_verify()
assert all(linked(m)==item for m,item in links.items()),'link identity changed during benchmark'
assert time.monotonic_ns()<=deadline and safe(resources(),'post_mib')
write(d/'complete.json',{'plan_sha256':plan_sha,'native_manifest_sha256':native_sha,
 'elf_sha256':{m:item[1]['elf_sha256'] for m,item in links.items()},
 'link_identities':{m:item[1] for m,item in links.items()},
 'cpu':cpu,'records':count,'raw_sha256':sha(d/'raw.jsonl'),'timing_sha256':sha(d/'timing.json'),
 'memory_sha256':sha(d/'memory.json'),'memory_repeat_sha256':sha(d/'memory-repeat.json')})
print('BENCH_DONE',count,sha(d/'complete.json'))
