"""Create only private, read-only-test compatibility archives from synthesized PR10e donors."""
import argparse
import hashlib
import json
import subprocess as sp
from pathlib import Path

PIN = {
    "exporter": "6b73d5a5ecaa0df5118f2a66742aa0d847b41ceb10d5ab61b63cad5539832f73",
    "worker": "0e7f508f3695a9c76d10da707ffa7d3520aa563910214ec09d8fbe4fae029686",
    "stage": "30fa038240ffe350f9b0c172890db407002f4a20ed98e757a3d960397948d0d9",
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def run(argv):
    return sp.run(argv, check=True, timeout=20, stdin=sp.DEVNULL, capture_output=True).stdout

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for k in (*PIN, "source-runs", "work"):
        cli.add_argument("--"+k, type=Path, required=True)
    a=cli.parse_args()
    for k,h in PIN.items():
        p=getattr(a,k)
        assert p.is_absolute() and p.resolve(strict=True)==p and sha(p.read_bytes())==h, k
    assert a.source_runs.is_absolute() and a.source_runs.resolve(strict=True)==a.source_runs
    assert a.work.is_absolute() and a.work.resolve()==a.work
    assert not a.work.is_relative_to(a.source_runs) and not a.source_runs.is_relative_to(a.work)
    a.work.mkdir(mode=0o700)
    result=[]
    for b in ("jsonl","sqlite"):
        for m in ("cut","control"):
            case=f"{b}-{m}"
            d=a.work/case
            d.mkdir(mode=0o700)
            [session]=[p.parent for p in (a.source_runs/(case+"-final")/"sessions").rglob("session.json")]
            j=session/("journal."+b)
            prior=sha(j.read_bytes())
            arch=d/"export.json"
            p=run(["bwrap","--die-with-parent","--ro-bind","/","/","--dev","/dev","--proc","/proc",
                   "--bind",str(d),str(d),"--chdir",str(d),"--clearenv","--","/usr/bin/env",
                   "PATH=/usr/bin","HOME="+str(d),"TMPDIR="+str(d),str(a.exporter),b,
                   str(a.worker),str(session),"--stage-compatibility-archive",str(arch)])
            assert sha(j.read_bytes())==prior
            raw=arch.read_bytes()
            x=json.loads(raw)
            m=x["manifest"]
            assert x["compatibility_archive_version"]==1 and m["legacy_records_included"] is True
            assert m["images"]==[] and m["complete_session"] is False
            hs=[]
            for r in x["rows"]:
                fields=("session_id","record_id","session_seq","timestamp_ms","execution_id","thread_id","turn_id")
                old=r["legacy_record"]
                assert all(old[k]==r[k] for k in fields)
                h=sha(json.dumps(old,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode())
                assert h==r["source_record_sha256"]
                hs.append(h)
            assert sha("".join(hs).encode())==m["typed_records_sha256"]==json.loads(p)["typed_records_sha256"]
            db=d/"stage.sqlite"
            receipt=d/"receipt.json"
            run([str(a.stage),"write",str(db),"68d85660-a6f6-443f-8e42-a59607162af1",m["session_id"],
                 "288144f0-370f-4167-b5d3-6190af341190",sha(raw),str(arch),str(receipt)])
            assert json.loads(run([str(a.stage),"verify",str(db),str(receipt)]))["rows"]==len(hs)
            result.append({"case":case,"rows":len(hs),"ordered_source_hash":m["typed_records_sha256"],
                           "receipt_sha256":sha(receipt.read_bytes())})
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
