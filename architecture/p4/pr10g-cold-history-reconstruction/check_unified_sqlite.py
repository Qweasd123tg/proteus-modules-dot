"""PR10g integration QA: independently compare a cold history fold over offline SQLite."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import uuid
from unified_source_oracle import STORAGE, encode, expected_select, file_sha, read_rows, require, stage_old_fixture

FORMAT = "sqlite-conversation-stage/v0"


def etag(value):
    return hashlib.sha256(encode(value,sort_keys=True)).hexdigest()


def run(args):
    p=subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=18)
    require(p.returncode==0,p.stderr[:1400])
    return json.loads(p.stdout)


def u64(n):
    return n.to_bytes(8, byteorder="big")


def canonical_order(value, schema):
    # A report assembled as a Rust JSON Value can sort keys, while
    # CanonicalMessage's serde representation orders struct members. The
    # independent old rows define struct order for these exact fixture shapes.
    if isinstance(schema,dict):
        require(isinstance(value,dict) and value.keys()==schema.keys(),"cold canonical object keys mismatch")
        return {k:canonical_order(value[k],old) for k,old in schema.items()}
    if isinstance(schema,list):
        require(isinstance(value,list) and len(value)==len(schema),"cold canonical array shape mismatch")
        return [canonical_order(item,old) for item,old in zip(value,schema,strict=True)]
    require(type(value) is type(schema),"cold canonical leaf type mismatch")
    return value


def physical_seal(scope,log,incarnation,header,rows):
    h=hashlib.sha256(b"proteus-record-store\0")
    def field(value):
        h.update(u64(len(value)))
        h.update(value)
    for value in (FORMAT.encode(), scope.encode(), log.encode(), incarnation.encode(), header):
        field(value)
    for ordinal,key,data in rows:
        h.update(b"\1"+u64(ordinal))
        field(key.encode())
        field(data)
    h.update(b"\0"+u64(len(rows)))
    return h.hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ("source-runs","run","exporter","stage","worker","fold"):
        parser.add_argument("--"+k,required=True,type=Path)
    a=parser.parse_args()
    for p in (a.source_runs,a.run,a.exporter,a.stage,a.worker,a.fold):
        require(p.is_absolute() and p.resolve()==p,"canonical absolute paths required")
    require(file_sha(a.worker)==STORAGE,"wrong old storage worker")
    require(not a.run.exists() and not a.run.is_relative_to(a.source_runs) and not a.source_runs.is_relative_to(a.run),"fresh isolated run required")
    a.run.mkdir(mode=0o700)
    results=[]
    for b in ("jsonl","sqlite"):
        for which in ("cut","control"):
            case=b+"-"+which
            src=a.source_runs/(case+"-final")
            local=a.run/case
            local.mkdir(mode=0o700)
            copied, prev, protected, check=stage_old_fixture(src,local/"copied-old",b,which)
            actual_rows=read_rows(copied,b)
            expected_selected,history_hash,n,expected_rows,deferred,typed,expected_messages=expected_select(actual_rows,b,which,prev["cold"])
            empty=local/"empty"
            empty.mkdir(mode=0o700)
            data=local/"ordered-facts.json"
            common=["bwrap","--die-with-parent","--dev","/dev","--proc","/proc"]
            protected_flags=[part for p,(cp,_) in protected.items() if p.name not in ("journal.sqlite-wal","journal.sqlite-journal")
                             for part in ("--ro-bind",str(cp),str(cp))]
            read=common+["--ro-bind","/","/","--bind",str(local),str(local),*protected_flags,
                         "--ro-bind",str(empty),str(src/"sessions"),"--ro-bind",str(empty),str(src/"project"),
                         "--chdir",str(local),"--clearenv","--","/bin/sh","-ec",
                         'test ! -e "$1"; shift; exec "$@"',"masked-donor",str(src/"project"/"smoke.txt"),
                         str(a.exporter),b,str(a.worker),str(copied),"--stage-ordered-facts-preview",str(data)]
            source=run(read)
            obj=json.loads(data.read_bytes())
            m=dict(session_id=prev["cold"]["session_id"],source_last_seq=len(expected_rows),source_history_revision=prev["cold"]["revision"]["history_revision"],
                   typed_records_sha256=typed,ordered_history_sha256=history_hash,history_messages=n,images=[],deferred=deferred,
                   row_count=len(expected_rows),ordered_rows_sha256=etag(expected_rows),complete_session=False)
            require(obj==dict(ordered_projection_version=1,manifest=m,rows=expected_rows),"export differs from independently decoded source")
            require(source["ordered_export_manifest_sha256"]==etag(m),"manifest hash differs")
            export_sha=file_sha(data)
            carrier=local/"carrier"
            carrier.mkdir(mode=0o700)
            trust=local/"external-receipt"
            trust.mkdir(mode=0o700)
            db=carrier/"offline.sqlite"
            receipt=trust/"receipt.json"
            ids=[str(uuid.uuid5(uuid.NAMESPACE_OID,"proteus-pr10f-synthetic "+case+" "+role)) for role in ("scope","log","incarnation")]
            r=run(common+["--ro-bind","/","/","--bind",str(carrier),str(carrier),"--bind",str(trust),str(trust),
                          "--chdir",str(carrier),"--clearenv","--",str(a.stage),"write",str(db),*ids,export_sha,str(data),str(receipt)])
            require(r==json.loads(receipt.read_bytes()),"receipt stdout / durable bytes mismatch")
            require((r["scope"],r["log_id"],r["incarnation"])==tuple(ids) and r["export_file_sha256"]==export_sha,"independent source pin mismatch")
            wanted_m={**m,"pinned_export_file_sha256":export_sha}
            require(r["source_manifest"]==wanted_m,"carrier provenance differs")
            require(list(carrier.iterdir())==[db],"unexpected SQLite sidecars")
            db_sha=file_sha(db)
            with closing(sqlite3.connect(db.as_uri()+"?mode=ro&immutable=1",uri=True,timeout=1)) as c:
                require(c.execute("PRAGMA quick_check").fetchall()==[("ok",)],"offline SQLite integrity")
                [header]=c.execute("SELECT singleton,format,scope,log_id,incarnation,source_manifest,row_count,seal_sha256 FROM stage_manifest").fetchall()
                rows=c.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence").fetchall()
            count=len(expected_rows)
            require(list(header[:5])==[1,FORMAT,*ids] and json.loads(header[5])==wanted_m and header[6]==count==r["rows"],"physical manifest mismatch")
            require([(i,k,json.loads(d)) for i,k,d in rows]==[(i,row["record_id"],row) for i,row in enumerate(expected_rows,1)],"missing, duplicated, changed, or out-of-order SQLite journal row")
            independent=physical_seal(*ids,header[5],rows)
            require(independent==header[7]==r["seal_sha256"],"independent physical seal differs")
            def cold_prefix(container, external):
                return common+["--ro-bind","/usr","/usr","--symlink","usr/lib","/lib","--symlink","usr/lib64","/lib64","--symlink","usr/bin","/bin",
                               "--tmpfs","/tmp","--ro-bind",str(container),"/relocated","--dir","/trust","--ro-bind",str(external),"/trust/receipt.json",
                               "--ro-bind",str(a.stage),"/inspect","--ro-bind",str(a.fold),"/fold","--chdir","/","--clearenv","--"]
            names=["minimal-cold",str(src),str(copied),str(a.worker),str(data),str(a.exporter)]
            locality='test ! -e "$1"; test ! -e "$2"; test ! -e "$3"; test ! -e "$4"; test ! -e "$5"; '
            def inspect(container, external):
                return run(cold_prefix(container,external)+["/bin/bash","-ec",
                           locality+"exec /inspect verify /relocated/offline.sqlite /trust/receipt.json",*names])
            def fold_cmd(container, external):
                return cold_prefix(container,external)+["/bin/bash","-e","-o","pipefail","-c",
                    locality+"/inspect extract /relocated/offline.sqlite /trust/receipt.json | /fold",*names]
            v=inspect(carrier,receipt)
            require(v==dict(verified=True,rows=count,seal_sha256=independent,last_selected_source_seq=count,complete_session=False),"cold destination-only proof mismatch")
            folded=run(fold_cmd(carrier,receipt))
            require(folded["history_revision"]==m["source_history_revision"] and folded["complete_session"] is False,"cold fold revision/scope mismatch")
            history=folded["history"]
            normalized=canonical_order(history,expected_messages)
            folded_hash=hashlib.sha256(b"".join(hashlib.sha256(encode(x)).digest() for x in normalized)).hexdigest()
            require(folded_hash==folded["history_sha256"]==history_hash and len(history)==n and history==expected_messages,
                    "cold native fold does not match the exact independent canonical messages")

            # This carrier is intentionally well-formed and honestly re-sealed,
            # but its semantic witness lies about the source history.  Merely
            # reading/echoing the pinned manifest would incorrectly return it.
            def reject_resealed(field, wrong, label, diagnostic):
                forged=local/(label+".json")
                forged_manifest={**m,field:wrong}
                require(forged_manifest[field]!=m[field],"invalid mismatch control")
                forged.write_bytes(encode(dict(ordered_projection_version=1,manifest=forged_manifest,rows=expected_rows)))
                forged_carrier=local/("carrier-"+label)
                forged_carrier.mkdir(mode=0o700)
                forged_db=forged_carrier/"offline.sqlite"
                forged_receipt=trust/(label+"-receipt.json")
                forged_pin=file_sha(forged)
                f=run(common+["--ro-bind","/","/","--bind",str(forged_carrier),str(forged_carrier),"--bind",str(trust),str(trust),
                             "--chdir",str(forged_carrier),"--clearenv","--",str(a.stage),"write",str(forged_db),*ids,forged_pin,str(forged),str(forged_receipt)])
                physical_only=inspect(forged_carrier,forged_receipt)
                require(physical_only["verified"] is True and f["seal_sha256"]==physical_only["seal_sha256"],"anti-echo carrier must have a valid physical seal")
                failure=subprocess.run(fold_cmd(forged_carrier,forged_receipt),stdin=subprocess.DEVNULL,text=True,capture_output=True,timeout=18)
                require(failure.returncode>0 and not failure.stdout.strip() and diagnostic in failure.stderr and not failure.stderr.startswith("bwrap:"),
                        "semantic fold accepted forged source witness or failed in unrelated code: "+repr((failure.returncode,failure.stderr[:900])))
            reject_resealed("ordered_history_sha256","0"*64,"history-digest-mismatch","reconstructed history differs from independent source witness")
            reject_resealed("source_history_revision",m["source_history_revision"]+1,"history-revision-mismatch","reconstituted history boundary does not match the receipt")
            check()
            require(file_sha(data)==export_sha and file_sha(db)==db_sha,"cold reader modified handoff/carrier")
            mixed=[i for i,_,data in rows if json.loads(data)["payload"].get("bindings")]
            require(mixed==[7],"dual single-record check")
            row=dict(backend=b,scenario=which,sqlite_rows=count,mixed_record_ordinals=mixed,
                     source_last_seq=count,history_messages=n,source_history_revision=m["source_history_revision"],
                     deferred=deferred,independent_byte_seal=independent,typed_source_sha256=typed,
                     original_and_backed_copy_unchanged=True,exact_rows_and_envelopes=True,
                     fresh_process_no_donor_or_export_files=True,complete_session=False,
                     folded_canonical_history_sha256=folded_hash,folded_canonical_history_exact=True,
                     bound_tool_result_materialized=any("ToolResult" in part["payload"] for msg in history for part in msg["parts"]),
                     valid_seal_but_forged_digest_rejected=True,valid_seal_but_forged_revision_rejected=True)
            results.append(row)
            print(json.dumps(row),flush=True)
    with (a.run/"results.json").open("x") as f:
        json.dump(results,f,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
