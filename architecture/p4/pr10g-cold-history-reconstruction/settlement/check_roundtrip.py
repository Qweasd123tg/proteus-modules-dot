#!/usr/bin/env python3
"""Read only the synthetic capture corpus; check a new isolated stage and fold."""
import argparse
import copy
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import uuid

from capture_fixture import CHILD, ROOT, WORKER_PIN, build, encode, sha, write

PIN = {
 "exporter": "557561d7a3ce704e8ddcfe8113cb3c0f3bcf3fda0c8b2b3b08a3520bf91e1350",
 "stage": "30fa038240ffe350f9b0c172890db407002f4a20ed98e757a3d960397948d0d9",
 "fold": "21dcfd337221c64494c91519963669d360fd768a6df2ba57a2bbef676cd79d1a",
 "worker": WORKER_PIN,
}
BWRAP = ["/usr/bin/bwrap","--die-with-parent","--dev","/dev","--proc","/proc"]
def digest(p): return sha(p.read_bytes())
def source_etag(r): return sha(encode(r,sort_keys=True))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in (*PIN.keys(), "oracle", "work"):
        p.add_argument("--"+k,required=True,type=Path)
    a=p.parse_args()
    for k,h in PIN.items():
        path=getattr(a,k).resolve(strict=True)
        assert digest(path)==h,k
        setattr(a,k,path)
    a.oracle=a.oracle.resolve(strict=True)
    a.work=a.work.resolve()
    a.work.mkdir(mode=0o700)
    assert not a.work.is_relative_to(a.oracle)
    ref=json.loads((a.oracle/"result.json").read_bytes())
    assert ref["synthetic_inputs_only"] is True
    summary={"schema":"proteus-pr10g-exact-capture-roundtrip/v0","pins":PIN,"synthetic_inputs_only":True,
             "positive":{}, "negative":{}}
    project=a.oracle/"project"
    synthetic, prefix, root_message=build(project)
    expected_files={}
    for case in synthetic:
        for backend in ("jsonl","sqlite"):
            [journal]=(a.oracle/f"{backend}-{case}"/"sessions").rglob(f"journal.{backend}")
            expected_files[(case,backend)]=journal
    preserved={path:digest(path) for path in expected_files.values()}

    def run(cmd, label, area, *, error=None):
        x=subprocess.run(cmd,stdin=subprocess.DEVNULL,capture_output=True,timeout=10,check=False)
        (area/f"{label}.stdout").write_bytes(x.stdout)
        (area/f"{label}.stderr").write_bytes(x.stderr)
        if error:
            assert x.returncode==1 and not x.stdout and error in x.stderr,(label,x.returncode,x.stderr)
            return
        assert x.returncode==0,(label,x.returncode,x.stderr)
        return json.loads(x.stdout)

    def exporter(area, backend, case):
        journal=expected_files[(case,backend)]
        new_file=area/"export.json"
        argv=BWRAP+["--ro-bind","/","/","--bind",str(area),str(area),
                    "--chdir",str(project),"--clearenv","--",a.exporter,backend,
                    a.worker,journal.parent,"--stage-ordered-facts-preview",new_file]
        error={"bad_late":b"changed its actual status/error/content", "wrong_root":b"root lifecycle changed thread_id"}.get(case)
        report=run(argv,"source",area,error=error)
        assert new_file.exists()==(error is None)
        return report,new_file

    def stage_and_fold(area, data, group, *, error=None):
        carrier=area/"carrier"
        carrier.mkdir(mode=0o700)
        trust=area/"trust"
        trust.mkdir(mode=0o700)
        db=carrier/"offline.sqlite"
        receipt_path=trust/"receipt.json"
        ids=[str(uuid.uuid5(uuid.NAMESPACE_OID,f"proteus-pr10g-capture/{group}/{k}"))
             for k in ("scope","log","incarnation")]
        exp_hash=digest(data)
        made=run(BWRAP+["--ro-bind","/","/","--bind",str(carrier),str(carrier),
                        "--bind",str(trust),str(trust),"--chdir",str(carrier),"--clearenv","--",
                        a.stage,"write",db,*ids,exp_hash,data,receipt_path],"write",area)
        assert made==json.loads(receipt_path.read_bytes())
        assert (made["scope"],made["log_id"],made["incarnation"])==tuple(ids)
        assert made["export_file_sha256"]==exp_hash
        stable=digest(db)
        assert sorted(c.name for c in carrier.iterdir())==[db.name]
        source=json.loads(data.read_bytes())
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as sql:
            assert sql.execute("PRAGMA quick_check").fetchall()==[("ok",)]
            physical=sql.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence").fetchall()
        assert [(seq,k,json.loads(payload)) for seq,k,payload in physical]==[
                   (r["session_seq"],r["record_id"],r) for r in source["rows"]]
        # Separate cold namespaces have no source project, Core exporter,
        # legacy modules, or handoff JSON. Read-only mounted stage/receipt files.
        cold=BWRAP+["--ro-bind","/usr","/usr","--symlink","usr/lib","/lib",
                    "--symlink","usr/lib64","/lib64","--symlink","usr/bin","/bin",
                    "--tmpfs","/tmp","--ro-bind",str(carrier),"/relocated","--dir","/trust",
                    "--ro-bind",str(receipt_path),"/trust/receipt.json","--ro-bind",str(a.stage),"/inspect",
                    "--ro-bind",str(a.fold),"/fold","--chdir","/","--clearenv","--"]
        locality='test ! -e "$1"; test ! -e "$2"; test ! -e "$3"; test ! -e "$4"; '
        names=["masked-source",str(project),str(data),str(a.exporter),str(a.worker)]
        verified=run(cold+["/bin/bash","-ec",locality+"exec /inspect verify /relocated/offline.sqlite /trust/receipt.json",*names],
                     "physical-verification",area)
        assert verified["verified"] is True and verified["rows"]==len(physical) and verified["seal_sha256"]==made["seal_sha256"]
        folded=run(cold+["/bin/bash","-e","-o","pipefail","-c",
                         locality+"/inspect extract /relocated/offline.sqlite /trust/receipt.json | /fold",*names],
                   "semantics",area,error=error)
        assert digest(db)==stable and digest(data)==exp_hash
        return made,folded

    # All accepted cases, both backends.
    base_exports={}
    for case in ("open","settled","late"):
        expect=ref["results"][case]
        summaries={}
        for backend in ("jsonl","sqlite"):
            root=a.work/f"{backend}-{case}"; root.mkdir(mode=0o700)
            report,data=exporter(root,backend,case)
            obj=json.loads(data.read_bytes()); rows=obj["rows"]; manifest=obj["manifest"]
            assert rows[0]["payload"]=={"kind":"turn_opened","base_history_revision":0}
            assert rows[0]["thread_id"]==ROOT and rows[6]["thread_id"]==CHILD and rows[7]["thread_id"]==ROOT
            assert rows[1]["payload"]["bindings"]==synthetic[case][1]["entry"]["payload"]["tool_results"]
            assert [r["source_record_sha256"] for r in rows]==[source_etag(r) for r in synthetic[case]]
            assert report["ordered_history_sha256"]==manifest["ordered_history_sha256"]==expect["transcript_sha256"]
            if case!="open":
                assert rows[8]["payload"]["fact"]["kind"]=="settled" and rows[8]["thread_id"]==ROOT
            receipt,folded=stage_and_fold(root,data,case)
            expected=prefix if case=="open" else prefix+[root_message]
            assert folded==dict(history=expected,history_revision=expect["history_revision"],
                                history_sha256=expect["transcript_sha256"],complete_session=False)
            summaries[backend]={"source_rows":len(rows),"raw_effects":2,"physical_results":expect["physical_tool_results"],
                                "root_settlements":expect["root_settlements"],"history_revision":folded["history_revision"],
                                "messages":len(expected),"sha256":folded["history_sha256"],"seal":receipt["seal_sha256"]}
            base_exports[case]=obj
        assert summaries["jsonl"]==summaries["sqlite"]
        summary["positive"][case]=summaries["jsonl"]

    # Reject malformed synthetic source DTOs in the normal old-reader ingress.
    for case in ("bad_late","wrong_root"):
        for backend in ("jsonl","sqlite"):
            root=a.work/f"{backend}-{case}"; root.mkdir(mode=0o700)
            exporter(root,backend,case)

    # Independently negative semantics controls. These were NOT emitted by a
    # trusted source. Build deliberately invalid synthetic handoff fixtures,
    # give each a valid independent physical seal, reject downstream.
    for case, baseline, row_num, error in [
        ("bad_late","late",10,b"presented tool result changed recorded status, error or content"),
        ("wrong_root","settled",9,b"foreign or already settled root"),
    ]:
        obj=copy.deepcopy(base_exports[baseline])
        row=obj["rows"][row_num-1]
        bad=synthetic[case][row_num-1]
        row["source_record_sha256"]=source_etag(bad)
        if case=="bad_late":
            assert row["payload"]["fact"]["kind"]=="presented_result"
            row["payload"]["fact"]["result"]=bad["entry"]["payload"]["result"]
        else:
            row["thread_id"]=CHILD
        obj["manifest"]["ordered_rows_sha256"]=source_etag(obj["rows"])
        obj["manifest"]["typed_records_sha256"]=sha(b"".join(r["source_record_sha256"].encode() for r in obj["rows"]))
        malformed=a.work/f"deliberately-invalid-{case}"; malformed.mkdir(mode=0o700)
        data=malformed/"synthetic-invalid-export.json"
        write(data,obj)
        _,folded=stage_and_fold(malformed,data,case,error=error)
        assert folded is None
        summary["negative"][case]={"source_both_backends_rejected":True,"sealed_destination_rejected":True,"error":error.decode()}
    assert all(digest(path)==pin for path,pin in preserved.items())
    write(a.work/"result.json",summary)
    print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
