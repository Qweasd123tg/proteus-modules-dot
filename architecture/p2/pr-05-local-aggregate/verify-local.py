"""Black-box case fixture for a sealed opt-in aggregate executable. Never touches user state."""
import argparse, hashlib, json, os, pathlib, sqlite3, stat, subprocess, sys, tempfile, uuid
from contextlib import closing

SOURCE = "sensor-fixture"
VALUES = [5, -4, 10, 0]
VARIANT = [-9, 4, 4, 2, -1]
CONTRACT = "aggregate/v1"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def expected(data):
    return {"count": len(data), "sum": sum(data), "min": min(data), "max": max(data)}

def request_hash(values):
    return digest(json.dumps({"values": values}, separators=(",", ":")).encode())

def exact_uuid(value):
    node = uuid.UUID(value)
    assert node.int and str(node) == value, value
    return value

class Lab:
    def __init__(self, host, store, base):
        self.host, self.store, self.base = host, store, base
        self.root = base / "store"
        self.root.mkdir(mode=0o700)
        self.cwd = base / "cwd"
        self.cwd.mkdir(mode=0o700)
        self.reports = []

    def command(self, mode, event, values=None, imp="fold", store=None, source=SOURCE):
        assert mode in ("run", "show")
        args = [str(self.host), "--root", str(self.root), "--store-worker", str(store or self.store),
                mode, "--source", source, "--event", event]
        if mode == "run":
            args += ["--implementation", imp, "--values=" + ",".join(map(str,values))]
        env = {"PATH": os.defpath, "LANG": "C", "HOME": str(self.cwd), "TMPDIR": str(self.cwd)}
        return subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, cwd=self.cwd, env=env, start_new_session=True)

    def collect(self, process, label, fail=False, either=False):
        try:
            out, err = process.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            import signal
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)
            raise AssertionError(f"{label}: timed out (not evidence of a classified deadline)")
        assert len(out)+len(err) < 64*1024, label
        self.reports.append({"case":label,"pid":process.pid,"exit":process.returncode,
                             "stdout_sha256":digest(out),"stderr_sha256":digest(err)})
        (self.base/f"{label}.stdout").write_bytes(out)
        (self.base/f"{label}.stderr").write_bytes(err)
        if fail or either and process.returncode:
            assert process.returncode > 0, (label, process.returncode, err)
            # An error must not emit an accepted outward receipt.
            assert b'"receipt"' not in out and (out or err), (label,out,err)
            return None
        assert process.returncode == 0, (label,process.returncode,out,err)
        assert len(out.splitlines()) == 1, (label,out)
        return json.loads(out),out

    def run(self, label, event, values, **kw):
        failed=kw.pop("fail",False)
        return self.collect(self.command("run",event,values,**kw),label,fail=failed)

    def show(self, label, event, **kw):
        failed=kw.pop("fail",False)
        return self.collect(self.command("show",event,**kw),label,fail=failed)

    def result(self, output, event, values, source=SOURCE):
        x, raw = output
        assert x["source"]==source and x["event"]==event and x["contract"]==CONTRACT, x
        exact_uuid(x["execution_id"])
        receipt=x["receipt"]
        exact_uuid(receipt["operation_id"])
        assert receipt["sequence"]==1, receipt
        assert receipt["accepted"]=={"schema_version":1,"contract":CONTRACT,
                  "input_sha256":request_hash(values),"result":expected(values)}, receipt
        return x, raw

    def snapshot(self):
        result={}
        for p in sorted(self.root.rglob("records.sqlite")):
            assert p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(self.root), p
            with closing(sqlite3.connect(p.as_uri()+"?mode=ro", uri=True)) as cx:
                ident=cx.execute("SELECT scope,log_id,format,incarnation,head FROM record_store_identity").fetchall()
                rows=cx.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence").fetchall()
                assert len(ident)==1 and ident[0][4]==len(rows)
                result[p.relative_to(self.root)] = (ident,rows)
        return result

    def store_file(self, receipt):
        wanted=receipt["operation_id"]
        paths=[self.root/p for p,(_,rows) in self.snapshot().items() if any(row[1]==wanted for row in rows)]
        assert len(paths)==1,(wanted,paths)
        return paths[0]

def matrix(lab):
    for label,invalid in [
        ("empty-input",[]),("too-many-values",[0]*65),("too-high",[1_000_001]),
        ("too-low",[-1_000_001]),("noninteger",[1.5]),("empty-source",[1]),
    ]:
        lab.run(label,"invalid-event",invalid,source="" if label=="empty-source" else SOURCE,fail=True)
        assert not any(lab.root.iterdir()), f"{label}: refused admission wrote state"
    fold, fold_raw = lab.result(lab.run("fold-new","fold-one",VALUES),"fold-one",VALUES)
    assert len(lab.snapshot()) == 1
    orig = lab.snapshot()
    assert lab.show("fold-cold","fold-one") == (fold,fold_raw)
    assert lab.run("fold-replay","fold-one",VALUES) == (fold,fold_raw)
    lab.run("fold-conflict","fold-one",VALUES[:-1]+[1],fail=True)
    assert lab.show("fold-after-conflict","fold-one") == (fold,fold_raw)
    assert lab.snapshot()==orig

    ordered,_=lab.result(lab.run("sorted-new","sorted-one",VALUES,imp="sorted"),"sorted-one",VALUES)
    extra,_=lab.result(lab.run("fold-second-input","fold-two",VARIANT),"fold-two",VARIANT)
    assert ordered["receipt"]["accepted"]==fold["receipt"]["accepted"]
    assert len({x["execution_id"] for x in (ordered,fold,extra)})==3
    assert len({x["receipt"]["operation_id"] for x in (ordered,fold,extra)})==3
    snap=lab.snapshot()
    assert len(snap)==3 and all(len(v[1])==1 for v in snap.values())

    # Race does not require both waiters to get success; unresolved/in-flight
    # may be explicit transient faults. Cold show must see one accepted row.
    left=lab.command("run","shared-race",VALUES)
    right=lab.command("run","shared-race",VALUES)
    out=[lab.collect(left,"race-left",either=True),lab.collect(right,"race-right",either=True)]
    assert any(v for v in out), "check subprocesses; neither admitted"
    raced=lab.result(lab.show("race-cold","shared-race"),"shared-race",VALUES)
    assert all(v is None or v==raced for v in out)
    assert len(lab.snapshot())==4 and all(len(v[1])==1 for v in lab.snapshot().values())

    # Each mutating step below is confined to our new disposable scope, and
    # it keeps the admitted event root. Never use a real journal here.
    known=lab.snapshot()
    db=lab.store_file(fold["receipt"])
    backup=lab.base/"test-db-backup"
    backup.mkdir()
    staged=[]
    for suffix in ("","-wal","-shm"):
        p=db.with_name(db.name+suffix)
        if p.exists():
            assert p.is_file() and not p.is_symlink()
            moved=backup/(p.name)
            p.rename(moved)
            staged.append((p,moved))
    assert staged and not db.exists()
    try:
        lab.show("lost-db-show","fold-one",fail=True)
        lab.run("lost-db-replay","fold-one",VALUES,fail=True)
        assert not db.exists(),"replay recreated vanished DB inside admitted event"
        raw=b"intentionally invalid temporary SQLite fixture\n"
        with db.open("xb") as f:
            f.write(raw)
        lab.show("corrupt-db-show","fold-one",fail=True)
        lab.run("corrupt-db-replay","fold-one",VALUES,fail=True)
        assert db.read_bytes()==raw,"replay changed corrupt DB"
        db.unlink()
    finally:
        for original,moved in staged:
            if not original.exists(): moved.rename(original)
    assert lab.snapshot()==known
    assert lab.show("fold-restored","fold-one")== (fold,fold_raw)

    missing_worker=lab.base/"does-not-exist"
    lab.show("unavailable-store-show","fold-one",store=missing_worker,fail=True)
    lab.run("unavailable-store-replay","fold-one",VALUES,store=missing_worker,fail=True)
    assert lab.snapshot()==known

    # Failure injection at storage handshake using a trusted disposable local
    # executable. Confirms the fence only if the event dir actually appears
    # before this observed failure. This fixture has no payload or real data.
    before={p.relative_to(lab.root) for p in lab.root.rglob("*") if p.is_dir()}
    marker=lab.base/"fixture-worker-started"
    poison=lab.base/"fixture-store-exit"
    assert "'" not in str(marker)
    poison.write_text(f"#!/bin/sh\nprintf '%s\\n' called > '{marker}'\nexit 77\n")
    poison.chmod(0o700)
    lab.run("reserved-handshake-fault","reserved-fault",VALUES,store=poison,fail=True)
    after={p.relative_to(lab.root) for p in lab.root.rglob("*") if p.is_dir()}
    assert marker.read_text()=="called\n" and before<after, "fault occurred before durable reservation"
    lab.show("reserved-fault-show","reserved-fault",fail=True)
    lab.run("reserved-fault-replay","reserved-fault",VALUES,fail=True)
    lab.run("reserved-changed-input","reserved-fault",VARIANT,fail=True)
    assert lab.snapshot()==known, "retry after fence dispatched/accepted"
    assert not (lab.root/"sessions").exists()
    assert not any(p.name=="sessions" for p in lab.root.rglob("*"))
    return {"native_cli_cases":len(lab.reports), "rows":sum(len(v[1]) for v in known.values()),
            "limits":["black-box DB view alone does not prove an absent worker invocation",
                      "separate cache/source evidence needed to prove two provider implementation launches",
                      "no signal-based cancel, deadline or ACK-lost tests by this script",
                      "whole trusted event root removal/rollback not covered"]}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--host",type=pathlib.Path,required=True)
    ap.add_argument("--store",type=pathlib.Path,required=True)
    ap.add_argument("--host-sha256",required=True)
    ap.add_argument("--store-sha256",required=True)
    ap.add_argument("--output",type=pathlib.Path,required=True,help="new path for sealed evidence, not a project/state directory")
    args=ap.parse_args()
    h,s=args.host.resolve(strict=True),args.store.resolve(strict=True)
    for p,sha in ((h,args.host_sha256),(s,args.store_sha256)):
        assert p.is_file() and p.stat().st_mode & stat.S_IXUSR
        assert digest(p.read_bytes())==sha
    out=args.output.resolve()
    out.mkdir(mode=0o700)
    lab=Lab(h,s,out)
    try:
        result=matrix(lab)
        assert digest(h.read_bytes())==args.host_sha256 and digest(s.read_bytes())==args.store_sha256
        result.update(host_sha256=args.host_sha256,store_sha256=args.store_sha256)
        (out/"RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
        print(json.dumps(result,indent=2))
    finally:
        (out/"process-receipts.json").write_text(json.dumps(lab.reports,indent=2)+"\n")

if __name__=="__main__":
    main()
