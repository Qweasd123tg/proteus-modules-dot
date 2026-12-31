"""Fresh hosted native-A command guard. No app modifications or compiler unless called."""
from pathlib import Path
import hashlib,json,os,signal,subprocess,time

MIB=1024*1024
ENTRY={'workspace':8192*MIB,'tmp':512*MIB,'memavailable':4096*MIB}
EARLY={'workspace':2048*MIB,'tmp':128*MIB,'memavailable':1536*MIB}
POST={'workspace':3072*MIB,'tmp':300*MIB,'memavailable':3072*MIB}
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write_json(path,data):
    with path.open('x')as f:json.dump(data,f,indent=2,sort_keys=True);f.write('\n')
def resources(workspace):
    def avail(p):s=os.statvfs(p);return s.f_bavail*s.f_frsize
    memory=next(int(l.split()[1])*1024 for l in Path('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:'))
    candidates=set()
    for line in Path('/proc/self/cgroup').read_text().splitlines():
        _,controllers,rel=line.split(':',2)
        if not controllers:
            root=Path('/sys/fs/cgroup');names=('memory.max','memory.current')
        elif 'memory'in controllers.split(','):
            root=Path('/sys/fs/cgroup/memory');names=('memory.limit_in_bytes','memory.usage_in_bytes')
        else:continue
        root=root.resolve();cur=(root/rel.lstrip('/')).resolve()
        assert cur.is_relative_to(root),(root,cur)
        candidates.add((root,*names))
        while cur!=root:
            candidates.add((cur,*names));cur=cur.parent
    for path,limit_name,current_name in candidates:
        limit=path/limit_name;current=path/current_name
        if not limit.exists()or not current.exists():continue
        cap=limit.read_text().strip()
        if cap=='max':continue
        ceiling=int(cap);used=int(current.read_text().strip())
        assert ceiling>=0 and used>=0
        memory=min(memory,max(0,ceiling-used))
    return {'workspace':avail(workspace),'tmp':avail('/tmp'),'memavailable':memory}
def safe(row,floor):return all(row[k]>=v for k,v in floor.items())
def preflight(workspace):
    row=resources(workspace);print('RESOURCE_ENTRY',row,flush=True)
    assert safe(row,ENTRY),('native build entry floor',row,ENTRY)
    return row
def stop(p):
    # Own child has start_new_session=True; never kill any other process.
    if p.poll()is None:
        try:os.killpg(p.pid,signal.SIGKILL)
        except ProcessLookupError:pass
    p.wait()
def on_signal(signum,_):
    raise InterruptedError(f'coordinator signal {signum}')
def tracked_command(label,argv,cwd,env,workspace,report,seconds,*,artifact_log=False,
                    stdout_cap=32*MIB,stderr_cap=16*MIB,entry_floor=EARLY,post_floor=EARLY):
    start=time.monotonic_ns();started_ns=time.time_ns()
    first=resources(workspace);assert safe(first,entry_floor),(label,first,entry_floor)
    d=report/label;d.mkdir(exist_ok=False)
    stdout=d/('cargo.jsonl' if artifact_log else 'stdout.txt')
    stderr=d/'stderr.txt';heart=d/'heartbeat.jsonl'
    minimum=first.copy();last_beat=0;position=0;partial=b'';artifacts=0;last_target=None
    p=None;reason=None;rc=None;finished=False
    previous={sig:signal.signal(sig,on_signal)for sig in (signal.SIGTERM,signal.SIGINT)}
    def scan_artifacts():
        nonlocal position,partial,artifacts,last_target,finished
        if not artifact_log:return
        with stdout.open('rb')as f:
            f.seek(position)
            extra=f.read(4*MIB);position=f.tell()
        if not extra:return
        lines=(partial+extra).split(b'\n');partial=lines.pop()
        assert len(partial)<=4*MIB,'oversized Cargo event line'
        for line in lines:
            try:e=json.loads(line)
            except(ValueError,UnicodeDecodeError):continue
            if e.get('reason')=='compiler-artifact':
                artifacts+=1;last_target=e.get('target',{}).get('name')
            elif e.get('reason')=='build-finished':finished=e.get('success')is True
    def sample():
        row=resources(workspace)
        for k in minimum:minimum[k]=min(minimum[k],row[k])
        return row
    def heartbeat(out,row,force=False):
        nonlocal last_beat
        now=time.monotonic_ns()
        if not force and now-last_beat<30*10**9:return
        last_beat=now
        scan_artifacts()
        beat={'elapsed_s':round((now-start)/1e9,3),'resources':row,'minimum_sampled':minimum.copy(),
              'compiler_artifacts':artifacts,'last_target':last_target,'stdout_bytes':stdout.stat().st_size,'stderr_bytes':stderr.stat().st_size}
        out.write(json.dumps(beat,separators=(',',':'))+'\n');out.flush()
        print('HEARTBEAT',label,json.dumps(beat,separators=(',',':')),flush=True)
    try:
        with stdout.open('xb')as a,stderr.open('xb')as b,heart.open('x')as beats:
            p=subprocess.Popen([str(x)for x in argv],cwd=cwd,env=env,stdout=a,stderr=b,start_new_session=True)
            try:
                while True:
                    try:p.wait(timeout=.5);break
                    except subprocess.TimeoutExpired:
                        row=sample()
                        if not safe(row,EARLY):reason='resource floor'
                        elif time.monotonic_ns()-start>seconds*10**9:reason='deadline'
                        elif os.fstat(a.fileno()).st_size>stdout_cap or os.fstat(b.fileno()).st_size>stderr_cap:reason='log budget'
                        heartbeat(beats,row)
                        if reason:stop(p);break
                rc=p.returncode
            except BaseException as e:
                reason='interrupted: '+repr(e)[:1024];stop(p);rc=p.returncode
                raise
            finally:
                end=sample()
                if artifact_log:
                    while position<stdout.stat().st_size:scan_artifacts()
                heartbeat(beats,end,True)
    finally:
        for sig,handler in previous.items():signal.signal(sig,handler)
        end=sample()
        if p is not None and p.poll()is None:stop(p)
        if not reason and rc!=0:reason='child failed'
        if not reason and (not safe(end,post_floor)or not safe(end,EARLY)):reason='post resource floor'
        if not reason and time.monotonic_ns()-start>seconds*10**9:reason='post deadline'
        if not reason and (stdout.stat().st_size>stdout_cap or stderr.stat().st_size>stderr_cap):reason='post log budget'
        if not reason and artifact_log and not finished:reason='missing successful Cargo build-finished'
        receipt={'label':label,'argv':[str(x)for x in argv],'rc':rc,'stop':reason,'started_wall_ns':started_ns,
            'elapsed_ns':time.monotonic_ns()-start,'resources_before':first,'resources_after':end,
            'minimum_sampled':minimum,'compiler_artifacts':artifacts,'last_target':last_target,'cargo_finished':finished,
            'entry_floor':entry_floor,'early_floor':EARLY,'post_floor':post_floor,
            'logs':{p.name:{'bytes':p.stat().st_size,'sha256':sha(p)}for p in (stdout,stderr,heart)if p.is_file()}}
        write_json(d/'receipt.json',receipt)
        print('COMMAND_DONE',label,receipt['rc'],receipt['stop'],receipt['compiler_artifacts'],flush=True)
    assert reason is None,receipt
    return receipt
