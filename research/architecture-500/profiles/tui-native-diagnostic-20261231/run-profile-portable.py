from pathlib import Path
import argparse,subprocess,os,time,hashlib,json,signal,shutil,re
p=argparse.ArgumentParser()
p.add_argument('binary')
p.add_argument('sha256')
p.add_argument('--cpu',type=int,default=8)
p.add_argument('--sites',type=int,default=0)
p.add_argument('--label',default='normal')
p.add_argument('scenarios',nargs='+')
a=p.parse_args()
binary=Path(a.binary).resolve()
root=Path(os.environ['PROTEUS_TUI_SOURCE']).resolve()
out=Path(os.environ['PROTEUS_PROFILE_OUT']).resolve()
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
assert digest(binary)==a.sha256
runs=[]
for scenario in a.scenarios:
    assert re.fullmatch(r'[a-z_]+',scenario)
    tag=f'{a.label}-{scenario}'
    space=out/tag
    space.mkdir(exist_ok=False)
    home=space/'home'
    for x in [home,space/'tmp',space/'config',space/'cache',space/'state',space/'data']:
        x.mkdir()
    env=os.environ.copy()
    env.update(HOME=str(home),TMPDIR=str(space/'tmp'),XDG_CONFIG_HOME=str(space/'config'),
        XDG_CACHE_HOME=str(space/'cache'),XDG_STATE_HOME=str(space/'state'),XDG_DATA_HOME=str(space/'data'))
    env.pop('OPENCODE_PERF_SITES',None)
    if a.sites:env['OPENCODE_PERF_SITES']=str(a.sites)
    cmd=['taskset','-c',str(a.cpu),str(binary),'--ignored','--exact',f'perf::{scenario}','--nocapture','--test-threads=1']
    started=time.monotonic()
    print('PROFILE_START',tag,'sites',a.sites,flush=True)
    assert digest(binary)==a.sha256
    rss_kib=0;hwm_kib=0;timeout=False
    with (space/'run.log').open('wb') as f:
        proc=subprocess.Popen(cmd,cwd=root,env=env,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
        limit=900 if scenario=='scroll_all' else 600
        while proc.poll() is None:
            try:
                status=Path(f'/proc/{proc.pid}/status').read_text().splitlines()
                for line in status:
                    if line.startswith('VmRSS:'):rss_kib=max(rss_kib,int(line.split()[1]))
                    if line.startswith('VmHWM:'):hwm_kib=max(hwm_kib,int(line.split()[1]))
            except (FileNotFoundError,ProcessLookupError,PermissionError):pass
            if time.monotonic()-started>limit or shutil.disk_usage(out).free<64*1024*1024:
                timeout=True
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(10)
                except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
                break
            try:proc.wait(0.5)
            except subprocess.TimeoutExpired:pass
    text=(space/'run.log').read_text(errors='replace')
    vals=[]
    for line in text.splitlines():
        match=re.fullmatch(r'(?:test perf::[a-z_]+ \.\.\. )?PERF (\{.*\})',line.strip())
        if match:
            try:vals.append(json.loads(match.group(1)))
            except json.JSONDecodeError:pass
    passed=proc.returncode==0 and '1 passed; 0 failed' in text and len(vals)==1 and vals[0].get('scenario')==scenario
    result=dict(scenario=scenario,label=a.label,sites=a.sites,sha256=a.sha256,exit=proc.returncode,passed=passed,
        perf=vals[0] if len(vals)==1 else vals,external_wall_s=time.monotonic()-started,
        observed_process_rss_kib=rss_kib,observed_process_hwm_kib=hwm_kib,timeout_or_low_tmp=timeout,
        proof_log_sha256=digest(space/'run.log'))
    (space/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    runs.append(result)
    print('PROFILE_RESULT',json.dumps(result,separators=(',',':')),flush=True)
    if a.sites:
        for line in text.splitlines():
            if line.startswith('PERF-SITE '):print(line,flush=True)
    if not passed:
        print('FAILED_LOG_TAIL', '\n'.join(text.splitlines()[-18:]),flush=True)
    if timeout:break
(out/f'{a.label}-results.json').write_text(json.dumps(runs,indent=2)+'\n')
print('PROFILE_BATCH_DONE',len(runs),flush=True)
