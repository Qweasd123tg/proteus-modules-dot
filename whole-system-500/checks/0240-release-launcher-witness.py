#!/usr/bin/env python3
"""Inert local witness. Do not install or invoke real Proteus, compilation or networking."""
from pathlib import Path
import os,sys,hashlib,json,tempfile,subprocess as sp,stat,tomllib
BASE=Path(__file__).resolve().parent
PRODUCT='proteus-coding-workflow-module'
MODEL='proteus-model-pack-module'
A='20261216T154455Z-241'
B='20261216T155501Z-902'
ARG=['--flag','','hello world','a$b','[ab]','--','x\ny','Проверка']
def shas(b):return hashlib.sha256(b).hexdigest()
def executable(p,t):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text('#!/usr/bin/python3 -B\n'+t)
    p.chmod(0o755)
def emit(script,dst):
    text=script.read_text()
    # Check syntax only, isolate write_launcher and its two inert writes.
    sp.run(['/bin/sh','-n',str(script)],check=True)
    body=text[text.index('write_launcher() {'):text.index('# Stage the host')]
    assert body.count('\nwrite_launcher "')==2 and body.count('chmod 755 ')==1
    assert all(x not in body for x in ('rm ','mv ','install.sh','cargo ','cp ','npm ','python3 ','curl ','git '))
    dst.mkdir()
    sp.run(['/bin/sh','-c','set -eu\nbin_tmp=$1\nmodule_tmp=$2\n'+body,'launcher-fixture',str(dst/'proteus'),str(dst/MODEL)],env={'PATH':'/usr/bin:/bin'},cwd=dst,check=True)
    for n in ('proteus',MODEL):
        assert stat.S_IMODE((dst/n).stat().st_mode)==0o755
        sp.run(['/bin/sh','-n',str(dst/n)],check=True)
    return {n:shas((dst/n).read_bytes()) for n in ('proteus',MODEL)}
def write_workers(prefix,key):
    body='''import os,sys,json
print(json.dumps([KEY,sys.argv,os.getcwd(),os.environ.get("PATH")]))
'''.replace('KEY',repr(key))
    executable(prefix/'bin'/PRODUCT,body)
    executable(prefix/'bin'/MODEL,body)
    executable(prefix/'proteus','''import os,sys,json,subprocess
print(json.dumps(dict(key=KEY,argv=sys.argv,cwd=os.getcwd(),real=os.path.realpath(sys.argv[0]),
                      env={k:os.environ.get(k)for k in ["PATH","HOME","PROTEUS_HOME","CDPATH","KEEP","PWD"]})),flush=True)
commands=json.loads(sys.stdin.readline())
for name in commands:
    r=subprocess.run([name,"worker arg",""],env={"PATH":os.environ["PATH"]},capture_output=True,text=True,check=True)
    print(r.stdout,end="")
'''.replace('KEY',repr(key)))
def simulate(mode,arm,sh,variant,base):
    alias=base/'working tree';alias.mkdir()
    # To ensure the generated wrappers do not resolve links via caller-controlled external commands.
    user=base/'user'
    write_workers(user,'external')
    (user/'bin'/'readlink').write_text('#!/bin/sh\necho unexpected resolve >&2\nexit 79\n')
    (user/'bin'/'readlink').chmod(0o755)
    root=base/'default home'/'.proteus' if variant=='default' else base/'physical'
    if variant=='colon-parent':root=base/'parent:label'/'physical'
    home=root
    if variant in ('alias','colon-parent'):
        home=base/'alias home';root.mkdir(parents=True);home.symlink_to(root)
    if variant=='relative':
        root=alias/'relative home';home=Path('relative home')
    if variant=='relative-parent':
        home=Path('../physical')
    if variant=='relative-alias':
        home=Path('linked');root.mkdir(parents=True);(alias/home).symlink_to(root)
    root.mkdir(parents=True,exist_ok=True)
    target='releases/'+A
    managed=variant in ('default','ordinary','alias','relative','relative-alias','relative-parent','colon-parent','same')
    if variant=='external':target='../outside/'+A
    if variant=='private':target='releases/hand-managed'
    if variant=='colon-id':target='releases/20261216T154455Z-1:other'
    if variant=='newline':target='releases/'+A+'\n'
    if variant=='plain':target='current'
    one=root/target;two=root/'releases'/B
    write_workers(one,'A');write_workers(two,'B')
    if variant=='newline':write_workers(root/'releases'/A,'not-selected')
    if variant=='external':write_workers(root/'releases'/A,'unrelated')
    if variant!='plain':(root/'current').symlink_to(target)
    d=base/'launch dir';digest=emit(BASE/mode/arm/'install.sh',d)
    path=str(user/'bin')+':/usr/bin:/bin'
    env={'PATH':path,'HOME':str(base/'default home'),'CDPATH':str(base/'ignored CDPATH'),'KEEP':' x ', 'PWD':str(alias)}
    if variant!='default':env['PROTEUS_HOME']=str(home)
    def interpreted(path):
        # Bash supplies the cwd-prefixed script path for a relative shebang; dash keeps it relative.
        return str(alias/path if sh[0]=='/bin/bash' else path)
    def launch():
        return sp.Popen([*sh,str(d/'proteus'),*ARG],cwd=alias,env=env,text=True,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE)
    def read_first(proc):
        line=proc.stdout.readline()
        if not line:raise AssertionError((mode,arm,sh,variant,proc.stderr.read()))
        return json.loads(line)
    def finish(proc):
        stdout,stderr=proc.communicate(json.dumps([PRODUCT,str(user/'bin'/PRODUCT)])+'\n',timeout=8)
        assert proc.returncode==0 and not stderr,(mode,arm,sh,variant,stderr)
        return [json.loads(l)for l in stdout.splitlines()]
    p=launch();head=read_first(p)
    switch=variant not in ('same','plain')
    if switch:
        pending=root/'.next'
        pending.symlink_to('releases/'+B)
        pending.replace(root/'current')
    worker,explicit=finish(p)
    nextproc=launch();nexthead=read_first(nextproc)
    nextworker,nextexplicit=finish(nextproc)
    expected='B' if switch else 'A'
    pinned=arm=='after' and managed
    first_root=home/('releases/'+A if pinned else 'current')
    next_root=home/('releases/'+B if arm=='after' and switch else 'releases/'+A if pinned else 'current')
    for h,prefix,identity,real in [(head,first_root,'A',one),(nexthead,next_root,expected,two if switch else one)]:
        assert h['key']==identity and h['real']==str((real/'proteus').resolve()),(mode,arm,variant,h,real)
        assert h['argv']==[interpreted(prefix/'proteus'),*ARG],(variant,h['argv'],prefix)
        assert h['cwd']==str(alias)
        for k in ['HOME','PROTEUS_HOME','CDPATH','KEEP','PWD']:
            assert h['env'][k]==env.get(k),(variant,k,h['env'][k],env.get(k))
        assert h['env']['PATH']==str(prefix/'bin')+':'+str(prefix)+':'+path, (arm,variant,h['env'],prefix)
    assert worker[0]==('A' if pinned else expected),(variant,worker)
    assert nextworker[0]==expected
    for w in [worker,explicit,nextworker,nextexplicit]:
        assert w[1][1:]==['worker arg',''] and w[2]==str(alias)
    assert explicit[0]==nextexplicit[0]=='external'
    r=sp.run([*sh,str(d/MODEL),*ARG],cwd=alias,env=env,text=True,capture_output=True,check=True)
    assert not r.stderr
    model=json.loads(r.stdout)
    assert model[0]==expected and model[1]==[interpreted(home/'current'/'bin'/MODEL),*ARG] and model[2:]==[str(alias),path]
    return dict(install=mode,arm=arm,layout=variant,shell=sh[0],digest=digest,selected=head['key'],late=worker[0],next=nextworker[0],standalone=model[0],spelling='release' if pinned else 'current')
def main():
    results=[]
    for mode in ('clean','stack'):
        for sh in (['/bin/sh'],['/bin/bash','--posix']):
            for variant in ['ordinary','same','default','alias','relative','relative-alias','relative-parent','colon-parent','external','plain','private','colon-id','newline']:
                runs=[]
                for arm in ('before','after'):
                    with tempfile.TemporaryDirectory(prefix='launch Пробел ',dir=BASE)as base:
                        runs.append(simulate(mode,arm,sh,variant,Path(base)))
                assert runs[0]['digest'][MODEL]==runs[1]['digest'][MODEL]
                results+=runs
    print('pairs',len(results)//2)
    for arm in ('before','after'):
        managed=[e for e in results if e['arm']==arm and e['layout'] in ('ordinary','default','alias','relative','relative-alias','relative-parent','colon-parent')]
        print(arm,'managed late mixed',sum(x['selected']!=x['late'] for x in managed),'/',len(managed))
    (BASE/'matrix.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()
