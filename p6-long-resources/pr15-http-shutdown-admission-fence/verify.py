"""Deterministic late HTTP session admission and response-drop witness."""
import argparse
from contextlib import ExitStack, closing
import hashlib
import http.client
import json
from pathlib import Path
import shutil
import tempfile
import time

BASE="76d3b1b11888f8e7226f2fed774b6f40c483e6fb"
BASE_ELF="420161a6942d707d1caaad64289b61fe206d7258408cdfb63da35c6d296fab59"
CAND="e670a2191d609b67217d59d967c0edbce3f9876c"
PINS={
    "verify.py":"71506927b7e8eaab5b3248085f11a0a903b0aa7bac1c1b0b0ee9238d594d51d7", "worker.py":"ba8308ef8984893695d72786bea97c83ca7508ba4ae593ce591946c5093ab77b", "child_exec.py":"0479a7c7cb175367a7da9f6ae45a283d86066f70066648653868d2c75554b0c6",
    "reference":"2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage":"9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
    "helper":"1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
}

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def main(a):
    assert min(shutil.disk_usage(p).free for p in (a.scratch,Path("/tmp")))>=2**31
    r=json.loads(a.receipt.read_bytes())
    tree=BASE if a.expect=="baseline" else CAND
    assert r["tree"]==tree and r["elf_sha256"]==a.sha==sha(a.cli)
    assert a.cli.stat().st_size==r["bytes"]
    with a.cli.open("rb") as f: assert f.read(4)==b"\x7fELF"
    assert (a.sha==BASE_ELF) == (a.expect=="baseline")
    files={k:getattr(a,k).resolve(strict=True) for k in ("cli","reference","storage")}
    files["helper"]=a.core_source.resolve(strict=True)/"examples/modules/component_runtime.py"
    assert all(sha(files[k])==PINS[k] for k in ("reference","storage","helper"))
    for n in ("verify.py","worker.py","child_exec.py"):
        assert sha(a.original/n)==PINS[n],n
    with tempfile.TemporaryDirectory(prefix="http-fence-",dir=a.scratch) as tmp:
        root=Path(tmp); staged=root/"fixture";staged.mkdir()
        text=(a.original/"verify.py").read_text()
        old="yield wd, proc, request, send"
        assert text.count(old)==1
        text=text.replace(old,"yield wd, proc, request, send, url.port, token")
        ns={"__file__":str(staged/"verify.py"),"__name__":"fenced_http_fixture"}
        exec(compile(text,"fenced_http_fixture","exec"),ns)
        shutil.copyfile(a.original/"worker.py",staged/"worker.py")
        launcher=(a.original/"child_exec.py").read_text()
        old="os.execv(exe, [exe, *sys.argv[1:]])"
        assert launcher.count(old)==1
        splice="""
import time
rfd,wfd=os.pipe()
if os.fork()==0:
    os.close(rfd)
    os.close(1)
    wd=Path(sys.argv[sys.argv.index("--cwd")+1])
    with os.fdopen(wfd,"wb") as pipe:
        for line in sys.stdin.buffer:
            if json.loads(line).get("type")=="cancel":
                (wd/"cancel_blocked").touch()
                end=time.monotonic()+3.5
                while not (wd/"finish_cancel").is_file() and time.monotonic()<end:
                    time.sleep(.005)
            pipe.write(line)
            pipe.flush()
    raise SystemExit(0)
os.close(wfd)
os.dup2(rfd,0)
os.close(rfd)
"""
        (staged/"child_exec.py").write_text(launcher.replace(old,splice+old))
        with ExitStack() as stack:
            wd,proc,_,send,port,token=stack.enter_context(ns["owner"](files,root/"app"))
            started=send("fixture start")
            assert started["status"]=="running"
            identities,polls=ns["pid_probe"](stack,wd,proc,files["cli"])
            starts=ns["events"](wd.parent/"owner.jsonl","SubagentStarted")
            assert len(starts)==1
            hdr={"Authorization":"Bearer "+token,"Content-Type":"application/json"}
            initiator=stack.enter_context(closing(http.client.HTTPConnection("127.0.0.1",port,timeout=5)))
            initiator.request("POST","/shutdown","{}",hdr)
            wait=time.monotonic()+4
            while not (wd/"cancel_blocked").exists():
                assert proc.poll() is None and time.monotonic()<wait,"no cancellation barrier"
                time.sleep(.005)
            assert not (wd/"cooperative_cancel").exists()
            def request(path,body):
                with closing(http.client.HTTPConnection("127.0.0.1",port,timeout=1.4)) as c:
                    c.request("POST",path,json.dumps(body),hdr)
                    v=c.getresponse();assert v.status==200
                    return json.loads(v.read(2**20))
            try:
                if a.expect=="candidate":
                    initiator.close()
                late=request("/new-session",{"id":"racing-new"})
                if a.expect=="candidate":
                    assert late["ok"] is False and "shutting down" in late["error"],late
                    duplicate=request("/request",{"type":"shutdown","id":"repeat-stop"})
                    assert duplicate["ok"] is False and "already shutting down" in duplicate["error"],duplicate
                    assert proc.poll() is None and all(not f.poll(0) for f in polls.values())
                else:
                    assert late["ok"] is True and late["output"]["session_dir"],late
            finally:
                (wd/"finish_cancel").touch()
            if a.expect=="baseline":
                reply=initiator.getresponse()
                assert reply.status==200 and json.loads(reply.read(2**20))["ok"]
            assert proc.wait(timeout=5)==0
            assert all(f.poll(1400) for f in polls.values())
            events=ns["events"](wd.parent/"owner.jsonl","SubagentFinished")
            assert len(events)==1 and events[0]["status"]=="cancelled"
            assert (events[0]["role"],events[0]["child_thread_id"])==(starts[0]["role"],starts[0]["child_thread_id"])
            assert json.loads((wd/"cooperative_cancel").read_text())==identities
            assert not (wd/"completed").exists()
            print(json.dumps({"tree":tree,"elf_sha256":a.sha,"initial_client_dropped":a.expect=="candidate",
                "late_new_session": "rejected" if a.expect=="candidate" else "accepted",
                "duplicate_rejected_without_early_exit":True if a.expect=="candidate" else None,
                "matched_cancelled_terminal":True,"owned_processes_exited":True},indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("original","cli","receipt","reference","storage","core-source","scratch"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--expect",choices=("baseline","candidate"),required=True)
    p.add_argument("--sha",required=True)
    main(p.parse_args())
