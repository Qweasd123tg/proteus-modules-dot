"""Native synthetic controller. Owns both generations' sandbox and custody."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import stat
import subprocess
import tempfile
import time

TEST = "app_server::http::tests::migrated_text::selected_sdk::e2d27_ordinary_send_persists_through_selected_sdk_worker"
LIMIT = 4 << 20

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def record(root, name):
    path = root / name
    assert not path.is_symlink() and path.resolve(strict=True) == path
    m=path.stat()
    assert stat.S_ISREG(m.st_mode) and (m.st_mode & 0o077)==0 and m.st_nlink==1
    assert 1 <= m.st_size <= LIMIT
    raw=path.read_bytes()
    assert len(raw)==m.st_size
    return json.loads(raw)

def create(path, data):
    with path.open("xb") as f:
        f.write(json.dumps(data,ensure_ascii=False,separators=(",",":")).encode())
        f.flush()
        os.fsync(f.fileno())

def not_running(pid):
    try:
        os.kill(pid,0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False

def reaped(*pids):
    until=time.monotonic()+8
    while not all(not_running(pid) for pid in pids):
        if time.monotonic()>until:
            raise RuntimeError("an old process is still present")
        time.sleep(.02)

def mk(root,name):
    q=root/name
    q.mkdir(mode=0o700)
    return q

def phase(root, phase, backend, executables):
    core,worker,ref,legacy=executables
    control=mk(root,phase)
    env=dict(PATH="/usr/bin:/bin",HOME=str(root/"home"),TMPDIR=str(root/"temp"),
             PROTEUS_E2D27_CONTROL=str(control),PROTEUS_TEST_E2D4_BACKEND=backend,
             PROTEUS_E2D30_PHASE=phase,PROTEUS_E2D30_CUSTODY=str(root/"temp"/"custody"),
             PROTEUS_E2D27_SDK_BIN=str(worker),PROTEUS_E2D27_SDK_SHA256=digest(worker),
             PROTEUS_TEST_REFERENCE_MODULE=str(ref),PROTEUS_TEST_SESSION_STORAGE_MODULE=str(legacy))
    if phase=="publish": env["PROTEUS_E2D29_GENESIS"]="1"
    if phase=="resume": env["PROTEUS_E2D30_PRIOR_CONTROL"]=str(root/"publish")
    cmd=[str(core),"--ignored","--exact",TEST,"--nocapture","--test-threads=1"]
    with subprocess.Popen(cmd,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT, start_new_session=True) as child:
        pid=child.pid
        try:
            raw=child.communicate(timeout=90)[0]
        except subprocess.TimeoutExpired:
            os.killpg(pid,signal.SIGKILL)
            raw=child.communicate()[0]
            print(raw.decode(errors="replace"),flush=True)
            raise
        log=raw.decode(errors="replace")
        print(log,flush=True)
        assert child.returncode==0 and log.count("1 passed; 0 failed")==1
    boot=record(control,"bootstrap.json")
    got=record(control,"result.json")
    marc=re.findall(r'E2D(?:29|30)_CORE_RESULT=(\{[^\n]+\})',log)
    report,=(json.loads(raw) for raw in marc)
    worker_pid=got["worker_pid"]
    assert worker_pid!=pid and report["worker_pid"]==worker_pid==boot["worker_pid"]
    assert report["generation"]==1 and report["legacy_calls"]==0
    assert len(got["history"])==got["messages"]==report["messages"]
    assert got["terminal"]["receipt"]["current"]==got["revision"]==report["revision"]
    reaped(pid,worker_pid)
    return dict(app=pid,worker=worker_pid,boot=boot,proof=got,report=report)

def private_path(root, value):
    p=Path(value)
    assert p.is_absolute() and p.resolve(strict=True)==p and p.is_relative_to(root/"temp")
    return p

def witness_state(root, custody, launch):
    b=record(custody,"baseline.json")
    result={}
    for name in ("donor","sibling"):
        p=private_path(root,b[name+"_journal"])
        result[name]=digest(p)
        assert result[name]==b[name+"_sha256"]
    r=private_path(root,b["init"]["receiver_root"])
    binding=launch["binding"]
    for k in ("scope","log_id"):
        assert re.fullmatch(r"[a-f0-9-]{36}",binding[k]),binding[k]
    db=private_path(root,str(r/binding["scope"]/binding["log_id"]/"conversation.sqlite"))
    st=db.stat()
    assert stat.S_ISREG(st.st_mode) and st.st_nlink==1
    directories=tuple(sorted(str(p.relative_to(r)) for p in r.rglob("*") if p.is_dir()))
    return result,(st.st_dev,st.st_ino),directories

def pair(root, backend, executables):
    mk(root,"home"); temp=mk(root,"temp"); c=mk(temp,"custody")
    one=phase(root,"publish",backend,executables)
    pin_files=("publication.json","baseline.json")
    pins={n:digest(c/n) for n in pin_files}
    before_files=witness_state(root,c,one["boot"]["launch"])
    term=one["proof"]["terminal"]
    create(c/"expected-terminal.json",term)
    two=phase(root,"resume",backend,executables)
    assert (one["app"],one["worker"])!=(two["app"],two["worker"])
    assert one["worker"]!=two["worker"] and one["app"]!=two["app"]
    prev=one["proof"]
    after=two["proof"]
    assert one["boot"]["launch"]["expected_head"]["state"]=="sealed_base"
    assert two["boot"]["launch"]["expected_head"]=={"state":"terminal","receipt":prev["terminal"]["receipt"]}
    assert one["boot"]["launch"]["binding"]==two["boot"]["launch"]["binding"]
    assert one["boot"]["launch"]["base_seal_sha256"]==two["boot"]["launch"]["base_seal_sha256"]
    assert two["boot"]["seed"]["seed"]["conversation"]["messages"]==prev["history"]
    assert after["history"][:4]==prev["history"] and len(after["history"])==6
    assert prev["revision"]=={"session_seq":1,"history_revision":3}
    assert after["revision"]=={"session_seq":2,"history_revision":4}
    assert after["terminal"]["receipt"]["predecessor"]==prev["revision"]
    assert after["terminal"]["receipt"]["owner"]!=prev["terminal"]["receipt"]["owner"]
    assert record(c,"expected-terminal.json")==term
    assert {n:digest(c/n) for n in pin_files}==pins
    assert before_files==witness_state(root,c,two["boot"]["launch"])
    return dict(donor=backend,order="core+worker stopped and gone before next spawn",
                source_and_sibling_unchanged=True,same_receiver_inode=True,old_core=one["app"],old_worker=one["worker"],
                new_core=two["app"],new_worker=two["worker"],same_binding=True,history_before=4,history_after=6,
                before=prev["revision"],after=after["revision"])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary",nargs=4,type=Path,metavar="ELF")
    a=p.parse_args()
    bins=[x.resolve(strict=True) for x in a.binary]
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="proteus-e2d30-") as root:
        root=Path(root)
        for backend in ("jsonl","sqlite"):
            result=pair(mk(root,backend),backend,bins)
            print("E2D30_CONTROLLER_RESULT="+json.dumps(result),flush=True)
if __name__=="__main__":
    main()
