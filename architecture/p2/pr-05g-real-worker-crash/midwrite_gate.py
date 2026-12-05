#!/usr/bin/env python3
"""Private Linux crash fixture. Never run a fault-instrumented worker on real data."""
import argparse
import json
import os
from pathlib import Path
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile

from process_gate import (Inotify, TYPED, calls, canonical, checkrow, filehash,
                          fmt_tag, need, only_host, physical, private, ro_result,
                          sha, snapshot, durable_snapshot)
from verify_torn_jsonl import verify_torn_prefix


def point(stream, pid, backend, committed):
    with selectors.DefaultSelector() as sel:
        sel.register(stream, selectors.EVENT_READ)
        need(sel.select(5), "worker did not reach physical in-write barrier")
    line = stream.readline(256)
    name = "COMMITTED" if committed else "BARRIER"
    want = f"PROTEUS_TEST_H2_{name} {backend} {pid}".encode()
    need(line.rstrip(b"\n") == want and line.endswith(b"\n"), "wrong in-write marker or PID")


def primary(root, backend):
    files = list(root.rglob("records." + backend))
    need(len(files) == 1 and files[0].is_file(), "expected one fixture primary")
    return files[0]


def bridge(normal, armed, trace, root, watch, fmt, crash_point):
    normal, armed, trace, root, watch = map(Path, (normal, armed, trace, root, watch))
    backend = fmt.split("-", 1)[0]
    committed = crash_point == "after"
    worker = None
    cfg = None

    def note(**obj):
        with trace.open("ab") as f:
            f.write(canonical(obj) + b"\n")

    try:
        for line in sys.stdin.buffer:
            req = json.loads(line)
            m = req["method"]
            if cfg is None:
                need(m == "initialize", "worker did not start with initialize")
                cfg = req["params"]["exports"][0]["module_config"]
                need(cfg["format"] == fmt_tag(fmt), "unexpected format")
                if cfg["mode"] == "create_new":
                    checkrow(cfg["admission"], cfg["binding"], 1)
                    exe = armed
                else:
                    need(cfg["mode"] == "open_existing" and cfg.get("admission") is None,
                         "unexpected write authority")
                    exe = normal
                worker = subprocess.Popen([str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.PIPE)
            mode = cfg["mode"]
            note(t="call", mode=mode, m=m)
            if m == "append_accepted":
                pp = req["params"]["params"]
                need(mode == "create_new" and pp["expected_sequence"] == 1, "unexpected append")
                checkrow(pp["row"], cfg["binding"], 2)
                p = primary(root, backend)
                baseline = p.read_bytes() if backend == "jsonl" else None
                a = cfg["admission"]
                expected = [(1, a["operation_id"], a)]
                need(physical(root, fmt) == expected, "H1 not physically proven before H2")
                worker.stdin.write(line)
                worker.stdin.flush()
                point(worker.stderr, worker.pid, backend, committed)
                if committed:
                    h2 = pp["row"]
                    committed_rows = expected+[(2,h2["operation_id"],h2)]
                    need(physical(root,fmt)==committed_rows,"barrier did not witness durable H2")
                    evidence = dict(committed_head_at_barrier=2,
                                    rows_sha256=sha(canonical(committed_rows)),
                                    accepted_candidate=h2["fact"]["candidate"])
                elif baseline is not None:
                    raw = p.read_bytes()
                    evidence = verify_torn_prefix(baseline, raw, pp["row"]["operation_id"])
                    evidence["post_kill_file_sha256"] = sha(raw)
                else:
                    need(physical(root, fmt) == expected, "open SQLite transaction exposed H2")
                    evidence = dict(committed_head_at_barrier=1, admitted_row_sha256=sha(canonical(expected)))
                (watch/("after_h2" if committed else "during_h2")).touch(exist_ok=False)
                worker.kill()
                need(worker.wait(3) == -signal.SIGKILL, "worker did not die by SIGKILL")
                need(not worker.stdout.read(1), "worker escaped the pre-reply barrier")
                note(t="killed", **evidence)
                return
            need(m in ("initialize", "accepted"), "unexpected worker operation")
            worker.stdin.write(line)
            worker.stdin.flush()
            raw = worker.stdout.readline()
            if not raw:
                need(m=="initialize" and mode=="open_existing" and backend=="jsonl",
                     "unexpected worker EOF")
                need(worker.wait(2)>0, "torn prefix did not terminate worker initialize")
                diagnostic = worker.stderr.read(4096)
                need(b"suffix missing or unconfirmed; cannot adopt" in diagnostic,
                     "worker EOF not a validated unadoptable suffix")
                note(t="init_eof", m=m, state="error", suffix_rejected=True,
                     diagnostic_sha256=sha(diagnostic))
                return
            reply = json.loads(raw)
            need(reply["id"] == req["id"] and "method" not in reply, "unexpected callback/reply")
            result = reply.get("result") or {}
            rec = dict(t="reply", m=m, state="error" if "error" in reply else result.get("state", "ok"))
            if "error" in reply:
                rec["suffix_rejected"] = "suffix missing or unconfirmed; cannot adopt" in json.dumps(reply["error"])
            note(**rec)
            if m == "initialize" and mode == "create_new":
                h = cfg["admission"]
                need(rec["state"] == "ok" and physical(root, fmt) == [(1, h["operation_id"], h)],
                     "no genuine initial receipt")
                (watch/"admitted").touch(exist_ok=False)
            sys.stdout.buffer.write(raw)
            sys.stdout.buffer.flush()
    except Exception as ex:
        note(t="failure", message=str(ex))
        raise
    finally:
        if worker is not None:
            if not worker.stdin.closed:
                worker.stdin.close()
            try:
                worker.wait(2)
            except subprocess.TimeoutExpired:
                worker.kill()
                worker.wait(2)


def shim_for(p, params):
    p.write_text("#!"+str(Path(sys.executable).resolve())+
                 "\nimport sys\nsys.dont_write_bytecode=True\nsys.path.insert(0,"+
                 repr(str(Path(__file__).resolve().parent))+
                 ")\nfrom midwrite_gate import bridge\nbridge(*"+repr(tuple(map(str, params)))+")\n")
    p.chmod(0o700)


def cold_safe(root, fmt, host, normal, watch, sandbox, expected_fault, committed, accepted):
    backend = fmt.split("-", 1)[0]
    exact = durable_snapshot(snapshot(root), fmt)
    seen = []
    for verb in ("show", "run"):
        t = sandbox/f"{verb}.jsonl"; shim = sandbox/f"{verb}.shim"
        shim_for(shim, (normal, normal, t, root, watch, fmt, "after" if committed else "before"))
        out, rows, opens = invoke(root, fmt, host, shim, watch, sandbox/"home", verb, t, not committed)
        only_host(opens)
        if committed:
            ro_result(rows, "verified_accepted")
            need(out==accepted and sha(canonical(physical(root,fmt)))==expected_fault["rows_sha256"],
                 "cold committed receipt diverged or modified actual H2")
        elif backend == "sqlite":
            ro_result(rows, "unconfirmed")
            self_rows = physical(root, fmt)
            need(len(self_rows) == 1 and self_rows[0][2]["fact"]["type"] == "admitted"
                 and sha(canonical(self_rows)) == expected_fault["admitted_row_sha256"],
                 "SQLite uncommitted H2 survived or H1 lost")
        else:
            need(calls(rows) == [("open_existing", "initialize")] and
                 sum(x.get("suffix_rejected",False) for x in rows) == 1,
                 "JSONL corruption was misrepresented as success or absence")
            need(filehash(primary(root, backend)) == expected_fault["post_kill_file_sha256"],
                 "cold path repaired/rewrote a torn journal without ownership")
        need(durable_snapshot(snapshot(root),fmt) == exact, "cold read or duplicate wrote durable data")
        seen.append(verb)
    return seen


def invoke(root, fmt, host, shim, watch, home, verb, trace, fail=True):
    cmd = [str(host), "--root", str(root), "--store-worker", str(shim), "--store-format", fmt,
           verb, "--source", "dual-fixture", "--event", "same"]
    if verb == "run":
        cmd += ["--implementation", "fold", "--values=5,-4,10,0"]
    mon = Inotify(watch)
    try:
        env = {k:str(home) for k in ("HOME","TMPDIR","XDG_STATE_HOME","XDG_CACHE_HOME","XDG_CONFIG_HOME","XDG_DATA_HOME")}
        p = subprocess.Popen(cmd, cwd=home, env=dict(env, PATH=os.defpath, LANG="C"), start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            out, err = p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate(timeout=4)
            raise ValueError("private mid-write fixture timeout")
        opens = mon.drain()
    finally:
        mon.close()
    rows = list(map(json.loads,trace.read_text().splitlines()))
    need(all(r["t"]!="failure" for r in rows), f"bridge failed: {rows}")
    need((p.returncode>0 and err and not out) if fail else (p.returncode==0 and out and not err),
         "unexpected host disposition, diagnostic sha256="+sha(err))
    need(not list(home.iterdir()), "unexpected writes outside fixture root")
    return out, rows, opens


def run(host, normal, armed, backend, crash_point):
    committed = crash_point=="after"
    with tempfile.TemporaryDirectory(prefix="proteus-h2-crash-") as tmp:
        p=Path(tmp); root=private(p/"state"); watch=private(p/"observe"); home=private(p/"home")
        exe=watch/"host"; shutil.copy2(host,exe);exe.chmod(0o700)
        need(filehash(exe)==filehash(host), "host copy mismatch")
        fmt=backend+"-execution-log"; trace=p/"initial.jsonl"; shim=p/"initial.shim"
        shim_for(shim, (normal,armed,trace,root,watch,fmt,crash_point))
        out, rows, opens=invoke(root, fmt, exe, shim, watch, home, "run", trace, not committed)
        need(opens==["host","admitted","host", "after_h2" if committed else "during_h2"],
             "not exactly one execution before crash")
        events=[i for i,row in enumerate(rows) if row["t"]=="killed"]
        need(len(events)==1, "no proven kill of actual writer")
        i=events[0]
        need(calls(rows[:i])==[("create_new","initialize"),("create_new","append_accepted")],
             "not a crash while handling real H2")
        recovery=rows[i+1:]
        if committed:
            ro_result(recovery,"verified_accepted")
            rec = json.loads(out)["receipt"]
            need(rec["accepted"]==TYPED==rows[i]["accepted_candidate"] and rec["sequence"]==2,
                 "incorrect reconciled typed result")
        elif backend=="sqlite":
            ro_result(recovery,"unconfirmed")
        else:
            need(calls(recovery)==[("open_existing","initialize")] and
                 sum(row.get("suffix_rejected",False) for row in recovery)==1, "no fail-closed recovery")
        checks=cold_safe(root,fmt,exe,normal,watch,p,rows[i],committed,out)
        return {"actual_writer_sigkill":True,"provider_execs":[1,0,0],"cold_paths":checks,
                "recovery_state":"H2/verified accepted" if committed else ("H1/unconfirmed" if backend=="sqlite" else "unadoptable suffix"),
                "physical_evidence":rows[i]}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for role in ("host","normal","armed"):
        ap.add_argument("--"+role, required=True, type=Path)
        ap.add_argument("--"+role+"-sha",required=True)
    ap.add_argument("--backend", choices=("sqlite","jsonl"), required=True)
    ap.add_argument("--point", choices=("before","after"), required=True)
    a=ap.parse_args()
    def checked(role):
        path=getattr(a,role).resolve(strict=True)
        need(path.is_file() and filehash(path)==getattr(a,role+"_sha"),"sealed binary mismatch")
        return path
    h,n,w=map(checked,("host","normal","armed"))
    need(len({h,n,w})==3 and len({a.host_sha,a.normal_sha,a.armed_sha})==3,"expected distinct binaries")
    case=run(h,n,w,a.backend,a.point)
    for role in ("host","normal","armed"):
        checked(role)
    print(json.dumps(dict(backend=a.backend,point=a.point,host=a.host_sha,normal=a.normal_sha,armed=a.armed_sha,case=case),sort_keys=True))


if __name__=="__main__":
    main()
