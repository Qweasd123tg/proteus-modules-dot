from pathlib import Path
import tempfile, subprocess, hashlib, json
import argparse
parser = argparse.ArgumentParser(description="Exact historical local WAL-choice check")
parser.add_argument("--lab", type=Path, required=True)
parser.add_argument("--store", type=Path, required=True)
parser.add_argument("--scratch", type=Path, required=True)
a = parser.parse_args()
LAB, STORE = (p.resolve(strict=True) for p in (a.lab, a.store))
PIN = ["5b8dc01a3bad9f2fad0b999745dd9f76e3f2dee2bfe2bf55019c2f4513629a38", "a3a3f23388a87adafcfcbfe0e06c8aafb99e5531f62a6cef75c6a1c7bcd39cd5"]
def sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()
assert [sha(p) for p in (LAB, STORE)] == PIN
def case(fmt):
    with tempfile.TemporaryDirectory(dir=a.scratch.resolve(strict=True)) as t:
        t=Path(t); root=t/"state"; root.mkdir(mode=0o700)
        def snap():
            return {p.relative_to(root).as_posix(): (p.stat().st_size, sha(p)) for p in root.rglob("*") if p.is_file()}
        def call(selected, verb, event, *tail):
            x=subprocess.run([LAB,"--root",root,"--store-worker",STORE,"--store-format",selected,verb,
                              "--source","cold-fixture","--event",event,*tail], cwd=t,stdin=subprocess.DEVNULL,
                capture_output=True,text=True,timeout=12,env={"PATH":"/usr/bin:/bin","LC_ALL":"C","HOME":str(t),"TMPDIR":str(t)})
            assert x.returncode != 0 and not x.stdout
            return x.stderr
        assert "compute outcome unconfirmed" in call(fmt,"run","pending","--implementation","fold","--values=-12,7,7")
        base=snap()
        assert base and not any(n.endswith(("-wal","-shm")) for n in base)
        call(fmt,"show","missing")
        assert base==snap()
        other="jsonl-execution-log" if fmt.startswith("sqlite") else "sqlite-execution-log"
        call(other,"show","pending")
        assert base==snap()
        assert "outcome unconfirmed" in call(fmt,"show","pending")
        after=snap()
        assert {k:after[k] for k in base}==base
        side={Path(k).name:v[0] for k,v in after.items() if k not in base}
        assert side==({"records.sqlite-shm":32768,"records.sqlite-wal":0} if fmt.startswith("sqlite") else {})
        assert "outcome unconfirmed" in call(fmt,"show","pending")
        assert snap()==after
        return {"format":fmt,"unknown_event_no_file_changes":True,"other_format_no_file_changes":True,
                "pending_unconfirmed":True,"authorized_cold_pending_added_only":side,
                "canonical_files_unchanged":True,"repeated_pending_no_file_changes":True}
cases=[case(x) for x in ("sqlite-execution-log","jsonl-execution-log")]
assert [case(x) for x in ("sqlite-execution-log","jsonl-execution-log")]==cases
print(json.dumps({"historical_private_lab_sha256":PIN[0],"store_sha256":PIN[1],"equal_pairs":2,"cases":cases},indent=2))
