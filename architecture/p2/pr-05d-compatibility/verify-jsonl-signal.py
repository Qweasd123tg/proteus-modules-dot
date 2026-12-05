"""Linux-only signal + post-commit lost-response test using the real private JSONL worker."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

PROXY = r"""
import json, os, sys, time, subprocess
from pathlib import Path
base=Path(CONFIG["base"])
mode=CONFIG["mode"]
worker=subprocess.Popen([CONFIG["store"]],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
def relay(line):
    worker.stdin.write(line)
    worker.stdin.flush()
    raw=worker.stdout.readline()
    assert raw
    return raw
def mark(name,message):
    tmp=base/(name+".tmp")
    tmp.write_text(json.dumps(message))
    tmp.replace(base/name)
def emit(raw):
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
def gate():
    deadline=time.monotonic()+5
    while not (base/"release").exists():
        assert time.monotonic()<deadline
        time.sleep(.001)
try:
    init=sys.stdin.buffer.readline()
    original=json.loads(init)
    binding=original["params"]["exports"][0]["module_config"]
    bind_mode=binding["mode"]
    with (base/"requests").open("a",encoding="ascii") as journal:
        journal.write(bind_mode+":initialize\n")
    response=relay(init)
    assert "result" in json.loads(response)
    if mode=="sigint-handshake" and bind_mode=="create_new":
        mark("holding",{"stage":"after real create_new","pid":os.getpid(),"group":os.getpgrp()})
        gate()
    emit(response)
    for line in sys.stdin.buffer:
        request=json.loads(line)
        method=request["method"]
        with (base/"requests").open("a",encoding="ascii") as journal:
            journal.write(bind_mode+":"+method+"\n")
        raw=relay(line)
        if method=="append_accepted" and mode in ("lost-ack", "sigint-lost-ack"):
            verified=json.loads(raw)
            assert verified["result"]["sequence"]==1, verified
            mark("committed",{"stage":"actual sealed JSONL worker replied","pid":os.getpid(),"group":os.getpgrp(),"receipt":verified["result"]})
            if mode=="sigint-lost-ack":
                gate()
            break  # We have definitely received the committed ACK, but host has not.
        emit(raw)
finally:
    worker.stdin.close()
    worker.wait(timeout=3)
"""


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def await_mark(file, proc, name, limit=8):
    deadline = time.monotonic() + limit
    while time.monotonic() < deadline:
        if file.exists():
            return json.loads(file.read_text())
        assert proc.poll() is None, (name, "host exited before witness", proc.returncode, proc.stderr.read())
        time.sleep(0.002)
    raise AssertionError((name, "witness did not appear"))


def inspect(root):
    paths = list(root.rglob("records.jsonl"))
    assert len(paths) == 1 and not list(root.rglob("records.sqlite")), paths
    raw = paths[0].read_bytes()
    lines = raw.splitlines(keepends=True)
    frames = [json.loads(line) for line in lines]
    header, *rows = frames
    count = int(header["head"], 16)
    assert count == len(rows) and int(header["end"], 16) == len(raw)
    assert header["format"] == "jsonl-aggregate/v1"
    assert header["prefix"] == hashlib.sha256(b"".join(lines[1:])).hexdigest()
    return ([(count,)], [(r["seq"], r["id"]) for r in rows], raw)


def main():
    ap = argparse.ArgumentParser()
    for name in ("host", "host-sha", "store", "store-sha", "output"):
        ap.add_argument("--"+name, required=True)
    modes = ("sigint-handshake", "lost-ack", "sigint-lost-ack")
    ap.add_argument("--only", choices=modes)
    a = ap.parse_args()
    host, store, output = Path(a.host).resolve(strict=True), Path(a.store).resolve(strict=True), Path(a.output).resolve()
    assert sha(host) == a.host_sha and sha(store) == a.store_sha
    output.mkdir(mode=0o700)
    reports = {}
    for mode in (a.only,) if a.only else modes:
        base = output / mode
        base.mkdir(mode=0o700)
        root = base / "state"
        root.mkdir(mode=0o700)
        proxy = base / "store-proxy"
        proxy.write_text("#!"+str(Path(sys.executable).resolve())+"\nCONFIG="+repr({"store":str(store), "base":str(base), "mode":mode})+"\n"+PROXY)
        proxy.chmod(0o700)
        fixed = [str(host),"--root",str(root),"--store-worker",str(proxy),"--store-format","jsonl"]
        event = ["--source","native-05c","--event",mode]
        run = ["run", *event, "--implementation", "fold", "--values=5,-4,10,0"]
        show = ["show", *event]
        kwargs = dict(cwd=base,start_new_session=True,env={"HOME":str(base),"PATH":os.defpath,"LANG":"C"},
                      stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        proc = subprocess.Popen(fixed+run,**kwargs)
        try:
            marker = await_mark(base/("holding" if mode=="sigint-handshake" else "committed"),proc,mode)
            assert marker["group"] != proc.pid, (mode, marker)  # separate actual group, not just source inspection
            if mode != "lost-ack":
                os.killpg(proc.pid, signal.SIGINT)
                # The hold guarantees no completion beats the delivered signal.
                # The observable guard in the eventual result confirms reception.
                time.sleep(0.08)
                (base/"release").touch()
            out, stderr = proc.communicate(timeout=12)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate(timeout=3)
        if mode == "sigint-handshake":
            assert proc.returncode > 0 and b"canceled before dispatch" in stderr and not out, (proc.returncode, out, stderr)
            assert (base/"requests").read_text().splitlines() == ["create_new:initialize"]
            head, rows, snapshot = inspect(root)
            assert (head,rows) == ([(0,)],[])
            repeat = subprocess.run(fixed+run, **kwargs, timeout=12)
            assert repeat.returncode > 0 and not repeat.stdout and b"outcome unconfirmed; no retry" in repeat.stderr, repeat
            assert (base/"requests").read_text().splitlines() == ["create_new:initialize","open_existing:initialize","open_existing:accepted"]
            assert inspect(root)[2] == snapshot
            reports[mode] = {"group_signal":True,"child_in_distinct_group":True,"no_accepted_row":True,"same_event_only_read":True}
        else:
            assert proc.returncode == 0 and not stderr,(proc.returncode,out,stderr)
            assert json.loads(out)["receipt"] == marker["receipt"]
            assert (base/"requests").read_text().splitlines() == ["create_new:initialize","create_new:append_accepted","open_existing:initialize","open_existing:accepted"]
            head,rows,snapshot = inspect(root)
            assert head==[(1,)] and len(rows)==1 and rows[0][0]==1
            final = subprocess.run(fixed+show,**kwargs,timeout=12)
            assert final.returncode == 0 and final.stdout == out and not final.stderr,final
            assert len(inspect(root)[1])==1 and inspect(root)[2] == snapshot
            reports[mode] = {"group_signal":mode!="lost-ack","child_in_distinct_group":True,"single_append":True,"actual_ack_dropped":True,"read_only_reconciliation":True,"same_cold_output_sha256":hashlib.sha256(out).hexdigest()}
    assert sha(host) == a.host_sha and sha(store) == a.store_sha
    (output/"RECEIPT.json").write_text(json.dumps(reports, indent=2)+"\n")
    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
