"""Execute real installer and both real launchers against isolated local stubs."""
from hashlib import sha256
import importlib.util
import itertools
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile

HEAD='''#!/usr/bin/env sh
set -eu
proteus_home="${PROTEUS_HOME:-${HOME}/.proteus}"
'''
CLI='''export PATH="${proteus_home}/current/bin:${proteus_home}/current:${PATH}"
exec "${proteus_home}/current/proteus" "$@"
'''
PROVIDER='exec "${proteus_home}/current/bin/proteus-model-pack-module" "$@"\n'
LAUNCHERS={"proteus":(HEAD+CLI).encode(),"proteus-model-pack-module":(HEAD+PROVIDER).encode()}
ARGS=["","два слова","--flag=literal\nline","$HOME","*","'quoted'","--","候補","text:colon"]
BODY='''import json, os, sys
from pathlib import Path
print(json.dumps({"tag": TAG, "exe": str(Path(sys.argv[0]).resolve()), "arguments": sys.argv[1:],
                  "path": os.environ["PATH"], "name": Path(sys.argv[0]).name},ensure_ascii=False))
raise SystemExit(int(os.environ.get("FIXTURE_EXIT","0")))
'''
FAULT='''import hashlib,json,os,sys
from pathlib import Path
command=Path(sys.argv[0]).name
trail=Path(os.environ["FIXTURE_TRAIL"])
existing=[json.loads(l) for l in trail.read_text().splitlines()] if trail.exists() else []
n=1+sum(row[0]==command for row in existing)
if command=="cat":
    assert sys.argv[1:]==[]
    source=sys.stdin.buffer.read()
    detail=[hashlib.sha256(source).hexdigest(),len(source)]
else:
    detail=sys.argv[1:]
with trail.open("a") as out:
    out.write(json.dumps([command,n,detail])+"\\n")
fail=(command==os.environ.get("FAULT_COMMAND") and
      n==int(os.environ.get("FAULT_ORDINAL","0")))
if fail:
    if command=="cat":
        sys.stdout.buffer.write(source[:12])
    sys.stderr.write(f"synthetic {command} failure {n}\\n")
    sys.exit(40+n)
if command=="cat":
    sys.stdout.buffer.write(source)
else:
    os.execv(os.environ["FIXTURE_REAL_CHMOD"],[os.environ["FIXTURE_REAL_CHMOD"],*sys.argv[1:]])
'''
def load(layout):
    file=layout/"scripts/test_install_staging.py"
    spec=importlib.util.spec_from_file_location("_installation_fixture",file)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.INSTALL==layout/"install.sh"
    return module
def worker(tag):
    return f"#!{sys.executable}\nTAG={tag!r}\n"+BODY
def emit(trace,obj,root):
    item=json.dumps(obj,separators=(",",":"),sort_keys=True,ensure_ascii=False)
    trace.update(item.replace(str(root),"<fixture>").encode()+b"\n")
def start_case(module,trace,shell,default,mask,fault=None):
    t=module.InstallStagingTests()
    t.setUp()
    try:
        home=t.root/"home Ω"
        home.mkdir()
        path=str(t.commands)+":/usr/bin:/bin"
        env={k:t.env[k] for k in ("PROTEUS_CONFIG_HOME","CARGO_TARGET_DIR",
                                 "PROTEUS_MODULES_SOURCE","INSTALL_TRACE")}
        env.update(HOME=str(home),LANG="C.UTF-8",PATH=path,TMPDIR=str(t.root),
                   PYTHONDONTWRITEBYTECODE="1",FIXTURE_TRAIL=str(t.root/"launcher-trail.jsonl"),
                   FIXTURE_REAL_CHMOD=shutil.which("chmod"))
        runtime=t.runtime
        bin_=t.root/"bin"
        if default:
            runtime=home/".proteus"
            t.runtime.rename(runtime)
            bin_=home/".local/bin"
        else:
            env.update(PROTEUS_HOME=str(runtime),PROTEUS_BIN_DIR=str(bin_))
        tools=Path(env["PROTEUS_MODULES_SOURCE"])
        fallback="current=(Path(os.environ.get('PROTEUS_HOME',Path(os.environ['HOME'])/'.proteus'))/'current')"
        for relative in ("tool/pi-tools/install.py","workflow/opencode-runtime/install.py"):
            source=tools/relative
            s=source.read_text()
            old="current=Path(os.environ['PROTEUS_HOME'])/'current'"
            assert s.count(old)==1
            source.write_text(s.replace(old,fallback))
        module.executable(t.target/"release/proteus",worker("first-cli"))
        package=tools/"package.py"
        package.write_text(package.read_text()+f"\nf.write_text({worker('first-provider')!r})\n")
        module.executable(t.commands/"date","#!/bin/sh\nprintf '%s\\n' '20400102T030405Z'\n")
        for prog in ("cat","chmod"):
            module.executable(t.commands/prog,f"#!{sys.executable}\n"+FAULT)
        if fault:
            env.update(FAULT_COMMAND=fault[0],FAULT_ORDINAL=str(fault[1]))
        run=subprocess.run([shell,str(module.INSTALL)],cwd=t.root,env=env,
            text=True,capture_output=True,umask=mask,timeout=10)
        status=40+fault[1] if fault else 0
        assert run.returncode==status,(run.returncode,run.stderr)
        trail=[json.loads(s) for s in Path(env["FIXTURE_TRAIL"]).read_text().splitlines()]
        current=runtime/"current"
        if fault:
            assert run.stderr==f"synthetic {fault[0]} failure {fault[1]}\n"
            assert os.readlink(current)=="releases/previous"
            assert list(sorted(x.name for x in bin_.iterdir()))==[]
            assert list(sorted(x.name for x in (runtime/"releases").iterdir()))==["previous"]
            assert [(r[0],r[1]) for r in trail]==(
                [("cat",1),("chmod",1),("cat",2),("chmod",2)][:2*(fault[1]-1)+(1 if fault[0]=="cat" else 2)]
            )
            r=next(i for i in trail if i[:2]==[fault[0],fault[1]])
            if fault[0]=="cat":
                contents=list(LAUNCHERS.values())[fault[1]-1]
                assert r[2]==[sha256(contents).hexdigest(),len(contents)]
            emit(trace,[shell,default,mask,fault,status,run.stderr,[x[:2] for x in trail]],t.root)
            return 0
        assert not run.stderr
        assert len(trail)==5
        assert [(r[0],r[1]) for r in trail]==[("cat",1),("chmod",1),("cat",2),("chmod",2),("chmod",3)]
        for n,(name,body) in enumerate(LAUNCHERS.items(),1):
            launcher=bin_/name
            assert launcher.read_bytes()==body
            assert stat.S_IMODE(launcher.stat().st_mode)==0o755
            assert [sha256(body).hexdigest(),len(body)]==next(r[2] for r in trail if r[:2]==["cat",n])
        assert (runtime/"releases/previous/sentinel").read_text()=="previous release"
        first=os.readlink(current)
        assert first.startswith("releases/20400102T030405Z-")
        emit(trace,[shell,default,mask,[r[:3] if r[0]=="cat" else r[:2] for r in trail],
                    run.stdout.replace(first.split("/")[-1],"<release>")],t.root)
        calls=0
        for version in ("first","second"):
            target=current.resolve()
            if version=="second":
                target=runtime/"releases"/"second snapshot"
                module.executable(target/"proteus",worker("second-cli"))
                module.executable(target/"bin/proteus-model-pack-module",worker("second-provider"))
                temp=runtime/".fixture-current"
                temp.symlink_to("releases/second snapshot")
                os.replace(temp,current)
            for kind,name in [("cli","proteus"),("provider","proteus-model-pack-module")]:
                launcher=bin_/name
                result=subprocess.run([launcher,*ARGS],env={**env,"FIXTURE_EXIT":str(6 if version=="second" else 0)},
                                cwd=t.root,text=True,capture_output=True,timeout=8)
                assert not result.stderr and result.returncode==(6 if version=="second" else 0)
                row=json.loads(result.stdout)
                binary=target/(name if kind=="cli" else f"bin/{name}")
                expected_path=f"{current}/bin:{current}:{path}" if kind=="cli" else path
                assert row==dict(tag=f"{version}-{kind}",exe=str(binary),arguments=ARGS,
                                 path=expected_path,name=name),(row,binary)
                row["exe"]=row["exe"].replace(first.split("/")[-1],"<release>")
                emit(trace,[shell,default,mask,kind,result.returncode,row],t.root)
                calls+=1
        assert os.readlink(current)=="releases/second snapshot"
        return calls
    finally:
        t.doCleanups()

def main(layout):
    module=load(layout)
    trace=sha256()
    n=calls=failures=0
    for shell,default,mask in itertools.product(("/bin/sh","/bin/bash"),(False,True),(0o022,0o077,0o002)):
        calls+=start_case(module,trace,shell,default,mask)
        n+=1
    for shell,default,fault in itertools.product(("/bin/sh","/bin/bash"),(False,True),
            (("cat",1),("cat",2),("chmod",1),("chmod",2))):
        calls+=start_case(module,trace,shell,default,0o077,fault)
        failures+=1
    print(dict(installs=n,launcher_calls=calls,injected_failures=failures),trace.hexdigest())

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
