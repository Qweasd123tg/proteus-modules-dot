#!/usr/bin/env python3
"""Use an empty scratch directory, exact pre/post apk.sh, and the pinned Maven JAR.

Example: python3 android-managed-zxing-timeout.py SCRATCH BEFORE AFTER JAR
Runs <70 s on Linux with /usr/bin/curl, loopback only. Deployed Android SDK is
not needed; this fixture stops at a javac double.
"""
import hashlib, http.server, os, pathlib, shutil, signal, subprocess, sys, threading, time
P=pathlib.Path
root=P(sys.argv[1]).resolve()
root.mkdir(parents=True, exist_ok=True)
assert not any(root.iterdir()), "use an empty scratch directory"
before, after = map(P, sys.argv[2:4])
JAR=P(sys.argv[4]).read_bytes()
assert hashlib.sha256(JAR).hexdigest()=='71de5d89341b5fcf5dd89da7f44e84d825d0e084cdf3ec77c9abe26b0f0ceb13'
MAVEN='https://repo.maven.apache.org/maven2/com/google/zxing/core/3.5.4/core-3.5.4.jar'
release=threading.Event()
entered={}

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        tag=self.path.split('/')[-1]
        if tag not in entered:
            self.send_error(404)
            return
        entered[tag].set()
        if tag.startswith('slow-'):
            assert release.wait(85), tag
        self.send_response(200)
        self.send_header('Content-Length',str(len(JAR)))
        self.end_headers()
        try: self.wfile.write(JAR)
        except (BrokenPipeError,ConnectionResetError): pass
    def log_message(self,*_): pass

def put(path, data, mode=0o644):
    path.parent.mkdir(parents=True,exist_ok=True)
    if isinstance(data,str): data=data.encode()
    path.write_bytes(data)
    path.chmod(mode)

def setup(tag, patch, abi, status):
    p=root/tag
    cwd=p/'gpui-lab'
    script=cwd/'apk.sh'
    put(script,(after if patch else before).read_bytes(),0o755)
    build=cwd/'build'
    cache=build/'core-3.5.4.jar'
    if status not in ('missing','explicit'):
        put(cache,JAR if status=='valid' else JAR[:8192])
    apk=build/f'Proteus-GPUI-Lab-{abi}.apk'
    put(apk,b'previous-complete-apk')
    put(apk.with_suffix('.apk.idsig'),b'previous-sidecar')
    put(cwd/'Cargo.toml','same manifest')
    put(cwd/'Cargo.lock','same lock')
    put(cwd/'native.sh','#!/bin/bash\nmkdir -p build\n',0o755)
    put(cwd/'notices.py',"from pathlib import Path\nimport sys\nPath(sys.argv[2]).write_text('fixture')\nprint((Path.cwd()/'upstream').resolve())\n")
    put(cwd/'upstream/src/android/java/dev/gpui/mobile/GpuiInputActivity.java','public class GpuiInputActivity extends NativeActivity {}')
    sdk=p/'SDK'
    sdk.mkdir()
    calls=p/'calls.log'
    checkpoint=p/'javac'
    bins=p/'bin'
    put(bins/'curl',"""#!/usr/bin/env python3
from pathlib import Path
import os,sys
maven, test_url, calls=(os.environ[k] for k in ('MAVEN','FIXTURE_URL','CALLS'))
args=sys.argv[1:]
assert args.count(maven)==1 and args[-2]=='-o'
with Path(calls).open('a') as stream: print(' '.join(args[:-1]),file=stream)
args[args.index(maven)]=test_url
os.execv('/usr/bin/curl',['curl','--disable','--noproxy','*',*args])
""",0o755)
    put(bins/'javac',"""#!/usr/bin/env python3
from pathlib import Path
from hashlib import sha256
import sys,os
jar=sys.argv[sys.argv.index('-classpath')+1].split(':',1)[1]
if sha256(Path(jar).read_bytes()).hexdigest()!=os.environ['DIGEST']:
    raise AssertionError('invalid jar passed verification')
Path(os.environ['JAVAC_MARK']).write_text('reached javac')
sys.exit(79)
""",0o755)
    env=os.environ.copy()
    env.pop('ZXING_JAR',None)
    env.update(PATH=f'{bins}:{env["PATH"]}',ANDROID_HOME=str(sdk),MAVEN=MAVEN,
               FIXTURE_URL=f'http://127.0.0.1:{server.server_port}/{tag}',CALLS=str(calls),
               JAVAC_MARK=str(checkpoint),DIGEST=hashlib.sha256(JAR).hexdigest())
    if status=='explicit':
        env['ZXING_JAR']=str(p/'invalid-explicit.jar')
    entered[tag]=threading.Event()
    return script,env,cache,apk,calls,checkpoint

def stable(apk):
    assert apk.read_bytes()==b'previous-complete-apk'
    assert apk.with_suffix('.apk.idsig').read_bytes()==b'previous-sidecar'
    assert not list(apk.parent.glob('apk.*'))

def launch(tag,patch,abi,status):
    script,env,cache,apk,calls,checkpoint=setup(tag,patch,abi,status)
    inode=cache.stat().st_ino if cache.exists() else None
    process=subprocess.Popen([str(script),abi],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
    return process,cache,apk,calls,checkpoint,inode

def complete(j,rc,reached):
    proc,cache,apk,calls,checkpoint,inode=j
    stdout,stderr=proc.communicate(timeout=5)
    assert proc.returncode==rc,(proc.args,proc.returncode,stdout,stderr)
    assert checkpoint.exists()==reached
    stable(apk)
    return stderr

server=http.server.ThreadingHTTPServer(('127.0.0.1',0), Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
jobs=[]
try:
    for abi in ('arm64-v8a','x86_64'):
        for patch in (False,True):
            tag=f'slow-{abi}-{patch}'
            row=launch(tag,patch,abi,'truncated')
            jobs.append((tag,patch,row))
    started=time.monotonic()
    for tag,patch,row in jobs: assert entered[tag].wait(5),tag
    for tag,patch,row in jobs:
        if patch:
            assert row[0].wait(timeout=65)==28,tag
            assert 'Operation timed out' in complete(row,28,False)
            assert row[1].read_bytes()==JAR[:8192] and row[1].stat().st_ino==row[-1]
            assert '--connect-timeout 15 --max-time 60' in row[3].read_text()
        else:
            assert row[0].poll() is None,tag
    assert 57 <= time.monotonic()-started <= 66,time.monotonic()-started
    release.set()
    for tag,patch,row in jobs:
        if not patch:
            complete(row,79,True)
            assert row[1].read_bytes()==JAR
    for abi in ('arm64-v8a','x86_64'):
        for patch in (False,True):
            for status in ('missing','valid','explicit'):
                tag=f'healthy-{abi}-{patch}-{status}'
                row=launch(tag,patch,abi,status)
                stderr=complete(row,1 if status=='explicit' else 79,status!='explicit')
                assert row[3].exists()==(status=='missing')
                assert entered[tag].is_set()==(status=='missing')
                if status!='explicit': assert row[1].read_bytes()==JAR
                if status=='valid': assert row[1].stat().st_ino==row[-1]
                if status=='explicit': assert 'ZXING_JAR' in stderr
    print('ANDROID_APK_STALLED_MANAGED_FETCH_CASES=16; real loopback HTTP/curl; both ABIs; stock waiting at fixed deadline; APK and sidecar untouched')
finally:
    release.set()
    for _,_,row in jobs:
        if row[0].poll() is None: os.killpg(row[0].pid,signal.SIGTERM)
    server.shutdown()

