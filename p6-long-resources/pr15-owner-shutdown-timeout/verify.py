"""Native bounded HTTP shutdown when its private peer cannot receive Cancel."""
import argparse
from contextlib import ExitStack, closing
import hashlib
import http.client
import json
from pathlib import Path
import shutil
import tempfile
import time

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
    tree=CAND
    assert r["tree"]==tree and r["elf_sha256"]==a.sha==sha(a.cli)
    assert a.cli.stat().st_size==r["bytes"]
    with a.cli.open("rb") as f: assert f.read(4)==b"\x7fELF"
    assert a.sha=="f9a77af47db05e20242a4152e14b7aaadf77ad4daec6625fc18fc3512bae3d49"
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
        old='"max_parallel": 2, "max_idle_processes": 0, "roles": roles'
        assert text.count(old)==1
        text=text.replace(old,'"max_parallel": 2, "max_idle_processes": 0, "cancel_grace_ms": 12000, "roles": roles')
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
                end=time.monotonic()+10.0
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
            initiator=stack.enter_context(closing(http.client.HTTPConnection("127.0.0.1",port,timeout=8)))
            started_at=time.monotonic()
            initiator.request("POST","/request",json.dumps({"type":"shutdown","id":"stop"}),hdr)
            wait=time.monotonic()+3
            while not (wd/"cancel_blocked").exists():
                assert proc.poll() is None and time.monotonic()<wait,"no cancellation barrier"
                time.sleep(.005)
            assert all(not f.poll(0) for f in polls.values())
            reply=initiator.getresponse()
            assert reply.status==200
            value=json.loads(reply.read(2**20))
            assert value["ok"] is False and "settlement not confirmed within 5s" in value["error"],value
            elapsed=time.monotonic()-started_at
            assert 4.5<=elapsed<=7.5,elapsed
            assert proc.wait(timeout=3)==0
            assert all(f.poll(1400) for f in polls.values())
            assert not (wd/"cooperative_cancel").exists()
            assert not (wd/"completed").exists()
            assert not ns["events"](wd.parent/"owner.jsonl","SubagentFinished")
            # Let only the synthetic relay notice EOF once the real Core and
            # Workflow have already been independently observed exiting.
            (wd/"finish_cancel").touch()
            print(json.dumps({"tree":tree,"elf_sha256":a.sha,"error_reply":True,
                "observed_4_5_to_7_5_second_window":True,"controller_budget_seconds":5,
                "configured_child_grace_seconds":12,"cooperative_cancel":False,
                "terminal_record":False,"owned_processes_exited_before_cleanup":True},indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("original","cli","receipt","reference","storage","core-source","scratch"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--sha",required=True)
    main(p.parse_args())
