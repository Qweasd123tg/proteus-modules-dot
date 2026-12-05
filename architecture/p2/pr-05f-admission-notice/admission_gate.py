#!/usr/bin/env python3
"""Native private opt-in admission-notice gate (Linux inotify, sealed actual binaries)."""
import argparse, ctypes, json, os, shutil, signal, struct, subprocess, sys, tempfile, time
from pathlib import Path
from process_gate import (
    TYPED, bridge, calls, durable_snapshot, filehash, need, physical, private,
    ro_result, sha, snapshot,
)

def holding_bridge(args, marker, release):
    """Hold only the first genuine successful reply (the bridge proved physical H1)."""
    if not marker:
        return bridge(*args)
    marker, release = Path(marker), Path(release)
    if marker.exists(): # reconciliation uses a second shim process after H1
        return bridge(*args)
    class PauseFirst:
        def __init__(self):
            self.buffer = self
            self.done = False
            self.raw = sys.stdout.buffer
        def write(self, frame):
            if not self.done:
                self.done = True
                marker.touch(exist_ok=False)
                deadline = time.monotonic() + 5
                while not release.exists():
                    need(time.monotonic() < deadline, "release of actual H1 ACK not seen")
                    time.sleep(.002)
            return self.raw.write(frame)
        def flush(self):
            self.raw.flush()
    old = sys.stdout
    sys.stdout = PauseFirst()
    try:
        bridge(*args)
    finally:
        sys.stdout = old

class KernelWitness:
    IN_OPEN = 0x20
    IN_MODIFY = 0x02
    def __init__(self, path):
        libc = ctypes.CDLL(None, use_errno=True)
        self.fd = libc.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
        need(self.fd >= 0, "Linux inotify unavailable")
        need(libc.inotify_add_watch(self.fd, os.fsencode(path), self.IN_OPEN | self.IN_MODIFY) >= 0,
             "private inotify watch unavailable")
    def drain(self):
        out = []
        while True:
            try:
                raw = os.read(self.fd, 65536)
            except BlockingIOError:
                return out
            at = 0
            while at < len(raw):
                wd, mask, _, size = struct.unpack_from("iIII", raw, at)
                at += 16
                need(wd >= 0 and not mask & 0x4000, "lost kernel evidence")
                name = raw[at:at+size].split(b"\0", 1)[0].decode("ascii")
                at += size
                if mask & self.IN_OPEN and name in ("host", "admitted", "terminal", "precommit"):
                    out.append(name)
                if mask & self.IN_MODIFY and name == "stdout":
                    out.append("notice_write")
    def close(self):
        os.close(self.fd)

class Lab:
    def __init__(self, path, host, worker, fmt):
        self.p, self.worker, self.fmt = path, worker, fmt
        self.home = private(path/"home")
        self.state = private(path/"state")
        self.watch = private(path/"witness")
        self.host = self.watch/"host"
        shutil.copy2(host, self.host)
        self.host.chmod(0o700)
        need(filehash(self.host) == filehash(host), "host witness binary differs")
        self.n = 0

    def run(self, *, verb="run", emit=False, drop=None, hold=False, broken=False, fail=False):
        self.n += 1
        tmp = private(self.p/f"run-{self.n}")
        trace, shim, ready, release = (tmp/x for x in ("trace", "bridge", "hold", "release"))
        args = tuple(map(str, (self.worker, trace, self.state, self.watch, self.fmt))) + (drop,)
        a = (args, str(ready) if hold else None, str(release) if hold else None)
        shim.write_text("#!" + str(Path(sys.executable).resolve()) +
                        "\nimport sys\nsys.dont_write_bytecode=True\nsys.path.insert(0," +
                        repr(str(Path(__file__).resolve().parent)) +
                        ")\nfrom admission_gate import holding_bridge\nholding_bridge(*" + repr(a) + ")\n")
        shim.chmod(0o700)
        cmd = [str(self.host), "--root", str(self.state), "--store-worker", str(shim), "--store-format", self.fmt,
               verb, "--source", "dual-fixture", "--event", "same"]
        if verb == "run":
            cmd += ["--implementation", "fold", "--values=5,-4,10,0"]
        if emit:
            cmd += ["--emit-admission"]
        stdout = self.watch/"stdout"
        if broken:
            reader, fd = os.pipe()
            os.close(reader)
        else:
            fd = os.open(stdout, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
        monitor = KernelWitness(self.watch)
        proc = None
        seen = []
        try:
            env = {k:str(self.home) for k in ("HOME","TMPDIR","XDG_STATE_HOME","XDG_CACHE_HOME","XDG_CONFIG_HOME","XDG_DATA_HOME")}
            proc = subprocess.Popen(cmd, cwd=self.home, env=dict(env, LANG="C", PATH=os.defpath),
                                    start_new_session=True, stdin=subprocess.DEVNULL, stdout=fd, stderr=subprocess.PIPE)
            os.close(fd)
            fd = None
            if hold:
                deadline = time.monotonic() + 5
                while not ready.exists():
                    need(proc.poll() is None and time.monotonic() < deadline, "actual initialized worker was not held")
                    time.sleep(.002)
                seen = monitor.drain()
                need(seen == ["host", "admitted"] and stdout.stat().st_size == 0,
                     "notice or provider appeared before ACK delivery: "+str(seen))
                release.touch(exist_ok=False)
            _, err = proc.communicate(timeout=15)
            seen += monitor.drain()
            out = b"" if broken else stdout.read_bytes()
        finally:
            if fd is not None:
                os.close(fd)
            if proc is not None and proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.communicate(timeout=4)
            monitor.close()
        records = [] if not trace.exists() else [json.loads(x) for x in trace.read_text().splitlines()]
        need(not any(x["t"]=="gate_failure" for x in records), "private bridge failed: "+str(records))
        need(not list(self.home.iterdir()), "notice created state outside fixture")
        need(proc.returncode > 0 and err if fail else proc.returncode == 0 and not err,
             self.fmt+" unexpected termination: "+str(proc.returncode)+", diagnostic sha256="+sha(err))
        return out,err,records,seen

def complete_lines(out, count):
    lines = out.splitlines(keepends=True)
    need(len(lines) == count and all(line.endswith(b"\n") for line in lines), "incomplete or extra stdout lines")
    return lines

def verify_notice(line, row):
    need(json.loads(line) == {"kind":"admitted","execution_id":row["execution_id"]},
         "notice is not exactly the bound execution identity")

def verify_h1(lab):
    rows = physical(lab.state, lab.fmt)
    need(len(rows) == 1 and rows[0][0] == 1 and rows[0][2]["fact"]["type"] == "admitted", "expected durable H1")
    return rows[0][2]

def verifiable_no_retry(lab):
    before = durable_snapshot(snapshot(lab.state),lab.fmt)
    row = verify_h1(lab)
    for verb in ("show","run"):
        out,_,trace,w = lab.run(verb=verb,emit=verb=="run",fail=True)
        need(not out and w==["host"], "pending event emitted or computed again")
        ro_result(trace,"unconfirmed")
        need(verify_h1(lab)==row and durable_snapshot(snapshot(lab.state),lab.fmt)==before,
             "cold read changed pending admission")

def validate_modern(make, fmt):
    early = make("early",fmt)
    out,_,trace,w = early.run(emit=True,drop="precommit_partial_request",hold=True,fail=True)
    need(w==["host","admitted","notice_write","host","precommit"],
         "complete notice not ordered before actual provider self-exec: "+str(w))
    verify_notice(complete_lines(out,1)[0],verify_h1(early))
    need(calls(trace)==[("create_new","initialize"),("create_new","append_accepted"),
                         ("open_existing","initialize"),("open_existing","accepted")],
         "early notice did not isolate final output")
    need(sum(r["t"]=="precommit_request_truncated" for r in trace)==1 and
         any(r.get("state")=="unconfirmed" for r in trace), "precommit fault unproved")
    verifiable_no_retry(early)

    broken = make("broken",fmt)
    out,err,trace,w = broken.run(emit=True,broken=True,fail=True)
    need(not out and w==["host","admitted"] and b"could not write admission" in err,
         "broken stdout computed or failed before confirmed H1")
    need(calls(trace)==[("create_new","initialize")] and any(r["t"]=="physical_H1" for r in trace),
         "broken stdout did not cross actual H1")
    verifiable_no_retry(broken)

    lost = make("lost",fmt)
    out,_,trace,w=lost.run(emit=True,drop="init",fail=True)
    need(not out and w==["host","admitted"], "unobserved init ACK emitted or caused provider launch")
    need(calls(trace)==[("create_new","initialize")] and any(r["t"]=="dropped_init" for r in trace) and
         any(r["t"]=="physical_H1" for r in trace), "genuine H1 ACK loss not witnessed")
    verifiable_no_retry(lost)

    yes = make("yes",fmt)
    out,_,trace,w=yes.run(emit=True)
    line,terminal=complete_lines(out,2)
    need(w==["host","admitted","notice_write","host","terminal","notice_write"],
         "success ordering: "+str(w))
    row=physical(yes.state,fmt)[0][2]
    verify_notice(line,row)
    output=json.loads(terminal)
    need(output["execution_id"]==row["execution_id"] and output["receipt"]["sequence"]==2 and
         output["receipt"]["accepted"]==TYPED, "terminal changed typed contract")
    before=durable_snapshot(snapshot(yes.state),fmt)
    for verb in ("show","run"):
        out,_,trace,w=yes.run(verb=verb,emit=verb=="run")
        need(out==terminal and w==["host","notice_write"], "H2 reopen or duplicate emitted admission or recomputed")
        ro_result(trace,"verified_accepted")
        need(durable_snapshot(snapshot(yes.state),fmt)==before,"H2 read changed authoritative state")
    no = make("no",fmt)
    out,_,_,w=no.run()
    need(out==terminal and w==["host","admitted","host","terminal","notice_write"],
         "unflagged command did not preserve one exact terminal line")
    return {"actual_precompute_complete_line":True,"broken_stdout_h1_no_compute":True,
            "lost_init_ack_no_notice":True,"duplicate_h1_h2_no_notice":True,"terminal_sha256":sha(terminal)}

def scenario(a,h,w,control):
    cases={}
    with tempfile.TemporaryDirectory(prefix="proteus-exlog-admission-notice-") as td:
        d=Path(td)
        def lab(label,fmt,host=h):
            return Lab(private(d/(fmt+"-"+label)),host,w,fmt)
        for name in ("sqlite","jsonl"):
            fmt=name+"-execution-log"
            if a.control_only:
                # Historical host does not support --emit-admission. This calibrates the
                # private combined IN_OPEN/IN_MODIFY witness without claiming notice.
                base=lab("calibrate",fmt)
                out,_,_,seen=base.run()
                need(seen==["host","admitted","host","terminal","notice_write"], "legacy witness calibration failed")
                complete_lines(out,1)
                cases[fmt]={"control_terminal_sha256":sha(out)}
                continue
            old=lab("old_flag_rejected",name)
            out,err,trace,seen=old.run(emit=True,fail=True)
            need(not out and b"--emit-admission requires" in err and not trace and seen==["host"] and
                 not list(old.state.iterdir()),"legacy flag accepted, touched store or failed after reserve")
            cases[fmt]=validate_modern(lab,fmt)
            cases[fmt]["old_flag_rejected_before_reservation"]=True
            if control:
                base=lab("prior_host",fmt,control)
                out,_,_,seen=base.run()
                need(seen==["host","admitted","host","terminal","notice_write"] and
                     sha(out)==cases[fmt]["terminal_sha256"], "previous host default stdout differs")
                cases[fmt]["byte_parity_previous_host"]=True
    return cases

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("host","host-sha","store","store-sha"):
        p.add_argument("--"+key,required=True)
    p.add_argument("--control-host")
    p.add_argument("--control-host-sha")
    p.add_argument("--control-only",action="store_true")
    a=p.parse_args()
    need(bool(a.control_host)==bool(a.control_host_sha), "control-host path and sha must be paired")
    h,w=map(lambda x:Path(x).resolve(strict=True),(a.host,a.store))
    c=Path(a.control_host).resolve(strict=True) if a.control_host else None
    pins=[(h,a.host_sha),(w,a.store_sha)]+([(c,a.control_host_sha)] if c else [])
    for path,digest in pins:need(filehash(path)==digest,"binary seal mismatch")
    cases=scenario(a,h,w,c)
    for path,digest in pins:need(filehash(path)==digest,"binary changed")
    print(json.dumps({"scope":"pre-notice witness control only" if a.control_only else "real P2 admission notice",
                      "cases":cases,"host":a.host_sha,"worker":a.store_sha,"control_host":a.control_host_sha},sort_keys=True))

if __name__=="__main__":
    main()
