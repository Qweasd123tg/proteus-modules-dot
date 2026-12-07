"""Create only fixture SQLite seeds from anchored staged archives, without mounting donors."""
import argparse
import json
from pathlib import Path
import subprocess
from unified_source_oracle import file_sha,require


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ("materializer","extractor","archives","archive-receipts","source-runs","run"):
        ap.add_argument("--"+name,type=Path,required=True)
    a=ap.parse_args()
    for p in vars(a).values(): require(p.is_absolute() and p.resolve()==p,"canonical explicit paths required")
    require(not a.run.exists() and all(not a.run.is_relative_to(s) and not s.is_relative_to(a.run)
                for s in (a.source_runs,a.archives)),"fresh seed root outside input roots")
    a.run.mkdir(mode=0o700)
    receipts={r["case"]:r for r in json.loads(a.archive_receipts.read_bytes())}
    results=[]
    for b in ("jsonl","sqlite"):
        for suffix in ("cut","control"):
            case=b+"-"+suffix
            src=a.source_runs/(case+"-final")
            archive_dir=a.archives/case
            db,receipt=archive_dir/"stage.sqlite",archive_dir/"receipt.json"
            pin=file_sha(receipt)
            before=file_sha(db)
            [manifest]=(src/"sessions").glob("*/*/session.json")
            old=json.loads(manifest.read_bytes())
            source=json.loads((src/"result.json").read_bytes())["cold"]
            rel=manifest.parent.relative_to(src)
            out=a.run/case
            out.mkdir(mode=0o700)
            (out/rel.parent).mkdir(mode=0o700,parents=True)
            require(source["typed_records_sha256"]==receipts[case]["ordered_source_hash"] and
                    pin==receipts[case]["receipt_sha256"],"wrong trusted input receipt")
            cmd=["bwrap","--die-with-parent","--new-session","--unshare-pid",
                 "--ro-bind","/usr","/usr","--symlink","usr/lib","/lib","--symlink","usr/lib64","/lib64","--symlink","usr/bin","/bin",
                 "--dev","/dev","--proc","/proc","--tmpfs","/tmp","--ro-bind",str(archive_dir),"/incoming",
                 "--ro-bind",str(a.materializer),"/kit/materialize.py","--ro-bind",str(a.extractor),"/kit/extract",
                 "--bind",str(out),"/seed","--chdir","/seed","--clearenv","--","/bin/sh","-ec",
                 'test ! -e "$1"; shift; exec /usr/bin/python3 -B /kit/materialize.py "$@"',
                 "no-donor",str(src),"--extractor","/kit/extract","--db","/incoming/stage.sqlite",
                 "--receipt","/incoming/receipt.json","--receipt-sha",pin,"--workspace",old["workspace_path"],
                 "--virtual-session",str(Path("/probe")/rel),"--session",str(Path("/seed")/rel)]
            p=subprocess.run(cmd,stdin=subprocess.DEVNULL,text=True,capture_output=True,timeout=16)
            require(p.returncode==0,p.stderr)
            r=json.loads(p.stdout)
            require(r["session_id"]==old["session_id"] and r["typed_records_sha256"]==source["typed_records_sha256"] and
                    r["source_last_seq"]==source["revision"]["session_seq"] and
                    r["history_revision"]==source["revision"]["history_revision"],"materializer source receipt mismatch")
            require(file_sha(db)==before and file_sha(receipt)==pin,"input archive or receipt changed")
            print(json.dumps(dict(case=case,source_seeded_no_donor=True,typed_source_sha256=r["typed_records_sha256"],
                                  seed_sqlite_sha256=file_sha(out/rel/"journal.sqlite"))),flush=True)
            results.append({**r,"case":case,"fixture_only":True})
    with (a.run/"seed-results.json").open("x") as f:
        json.dump(results,f,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
