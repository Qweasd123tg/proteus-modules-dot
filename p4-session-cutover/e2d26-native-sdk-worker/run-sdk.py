"""Drive a synthetic converter-owned Modules worker via the real Rust SDK."""
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time

from run_bridge_import import WITNESS
from sdk_client import Client, check_ack, operation

Witness, collect, emit, frame, next_output, cap = (
    WITNESS[k] for k in ("Witness","collect","emit","frame","next_output","cap")
)

class SdkWorker:
    def __init__(self, exe, test, env, cwd):
        self.child=subprocess.Popen(
            ["/bin/bash", "-c", 'exec 3>&1 1>&2; exec "$@"', "sdk-fixture",
             exe, "--ignored", "--exact", test, "--nocapture", "--test-threads=1"],
            cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.wire=queue.Queue()
        self.logs=queue.Queue()
        for stream, queue_ in [(self.child.stdout,self.wire),(self.child.stderr,self.logs)]:
            threading.Thread(target=collect,args=(stream,queue_),daemon=True).start()

    def seed(self, deadline):
        marker=b"E2D26_SEED="
        while (line:=next_output(self.logs,deadline)) is not None:
            if marker in line:
                return json.loads(line.split(marker,1)[1])
            emit(line)
        raise RuntimeError("SDK worker did not produce selected seed")

    def read(self, deadline):
        line=next_output(self.wire,deadline)
        assert line is not None, "SDK worker EOF"
        return json.loads(line)

    def done(self, deadline):
        assert next_output(self.wire,deadline) is None, "unsolicited protocol frame"
        passed=False
        persisted=[]
        while (line:=next_output(self.logs,deadline)) is not None:
            emit(line)
            if b"E2D26_PERSISTED=" in line:
                persisted.append(json.loads(line.split(b"E2D26_PERSISTED=",1)[1]))
            passed |= b"1 passed; 0 failed; 0 ignored" in line
        assert passed and self.child.wait(timeout=4)==0, "Module native witness failed"
        result,=persisted
        assert result["facts"]==5 and result["messages"]==6 and result["revision"]=={"session_seq":2,"history_revision":4}

    def stop(self):
        if self.child.poll() is None:
            self.child.kill()
        self.child.wait(timeout=4)
        for stream in self.child.stdin,self.child.stdout,self.child.stderr:
            if not stream.closed: stream.close()

def run(backend, core, modules, module_test, ref, legacy):
    core_name = "app_server::http::tests::migrated_text::selected_core_send_waits_for_durable_modules_finish"
    with tempfile.TemporaryDirectory(prefix="proteus-e2d26-") as temp:
        tmp=Path(temp)
        seed,trace,history=(tmp / n for n in ("seed.json","trace.json","history.json"))
        env={"HOME":temp,"TMPDIR":temp,"PATH":"/usr/bin:/bin"}
        m=SdkWorker(modules,module_test,dict(env,PROTEUS_TEST_E2D4_BACKEND=backend),tmp)
        c=None
        deadline=time.monotonic()+90
        try:
            boot=m.seed(deadline)
            boot_seed,launch=boot["seed"],boot["launch"]
            assert boot_seed["boundary"]=={"session_seq":1,"history_revision":3}
            assert launch["mode"]=="continue_existing" and launch["expected_head"]["state"]=="terminal"
            assert launch["expected_head"]["receipt"]["current"]==boot_seed["boundary"]
            seed.write_bytes(json.dumps(boot_seed,ensure_ascii=False).encode())
            sdk=Client(lambda req: frame(m.child.stdin,req),lambda: m.read(deadline))
            sdk.init(launch)
            c=Witness(core,core_name,dict(env,PROTEUS_E2D23_SEED=str(seed),PROTEUS_E2D23_TRACE=str(trace),
                  PROTEUS_E2D23_HISTORY=str(history),PROTEUS_TEST_REFERENCE_MODULE=ref,
                  PROTEUS_TEST_SESSION_STORAGE_MODULE=legacy),tmp)
            records=[]
            for op in ("open",*("fact",)*5,"finish"):
                req=c.event(b"E2D24_REQ",deadline)
                assert req["op"]==op
                records.append(req)
                outcome=sdk.request(operation(req))
                ack=check_ack(req,outcome)
                if op=="finish":
                    status=sdk.request(dict(op="terminal_status",owner=req["owner"]))
                    assert status==dict(result="committed",terminal=outcome["terminal"])
                frame(c.child.stdin,ack)
            c.child.stdin.close()
            c.done(deadline)
            assert trace.stat().st_size <= cap and history.stat().st_size <= cap
            assert json.loads(trace.read_bytes())==records
            term=json.loads(outcome["terminal"]["body"])
            rows=boot_seed["seed"]["conversation"]["messages"]+term["body"]["history"]["messages"]
            assert len(rows)==6 and json.loads(history.read_bytes())==rows
            m.child.stdin.close()
            m.done(deadline)
            print(f"E2d26 backend={backend} SDK_process=PASS records=7 durable_status=exact",flush=True)
        finally:
            if c is not None: c.stop()
            m.stop()

if __name__=="__main__":
    if len(sys.argv)!=6: raise SystemExit("usage: run-sdk.py CORE_LIBTEST MODULES_LIBTEST SDK_TEST REFERENCE_WORKER LEGACY_STORAGE_WORKER")
    core,modules,name,ref,legacy=sys.argv[1:]
    for backend in ("jsonl","sqlite"):
        run(backend,core,modules,name,ref,legacy)
