"""Open freshly materialized text-only SQLite using the unchanged stock writer.

The archive materializer is deliberately separate. Compare old typed logical
rows, not old physical codec bytes. The new session file is a private stock
schema-21 copy, not a neutral live writer or a production activation.
"""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import uuid
from unified_source_oracle import (CORE, STORAGE, MARKER, encode, expected_select,
                                   file_sha, read_rows, require, stage_old_fixture)
from run_private_resume import INTRO, REPLY

REF="bcf0b16a2b63cc3c3649d9edb67bbca4940ff551437562013cd3d608c526545f"
MODEL="859917bc6afdbb25fd3eea3d57f31cb53d42a0ced0f89b6e8c7cbc48b68f25d7"
RUNTIME="1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048"
MODEL_REL="crates/proteus-core/tests/fixtures/process_model.py"
RUNTIME_REL="examples/modules/component_runtime.py"


def save(p,obj):
    with p.open("x") as f:
        json.dump(obj,f,indent=2,ensure_ascii=False)
        f.write("\n")


def settings(backend,sid):
    def ident(t):
        return str(uuid.uuid5(uuid.NAMESPACE_URL,"pr11 stock legacy write synthetic "+sid+" "+t))
    terminal={"kind":"response","response":{"messages":[{
                  "id":ident("response"),"role":"Assistant","phase":None,
                  "parts":[{"part_id":ident("part"),"provenance":"model","scope":"conversation","payload":{"Text":{"text":REPLY}}}],
                  "name":None,"tool_call_id":None,"metadata":None}],
                  "tool_calls":[],"finish_reason":"Stop","provider_metadata":None}}
    caps={f"supports_{k}":bool(k in ("streaming","system_role","developer_role")) for k in
          ["parallel_tool_calls","freeform_tools","json_schema","cache_hints","reasoning_config","file_input","tools","streaming","system_role","developer_role","image_input"]}
    caps.update(provider_hosted_tools=[],max_input_tokens=16000,max_output_tokens=2048)
    name="fixed-fixture"
    return {"active_provider":name,"providers":{name:{"provider":name,"model":"fixture","stream":True}},
            "modules":{"workflow":"coding.single_loop","context":"simple","policy":"allow_all","session_storage":backend},
            "agent_control":{"surface":"none"},"tools":{"enabled":[]},
            "components":{
                "storage":{"command":"/kit/storage","exports":{"session_storage":{backend:{}}},"transport":{"max_frame_bytes":134217728}},
                "reference":{"command":"/kit/reference","exports":{"workflow":{"coding.single_loop":{}},"context":{"simple":{}},"policy":{"allow_all":{}}}},
                "fixture":{"command":"/usr/bin/python3","args":["-B","/kit/run.py","model"],"exports":{"model":{name:{}}}}},
            "module_config":{"model":{name:{"descriptor":{"adapter_id":"fixture","capabilities":caps,"hosted_tools":[]},"terminal":terminal}}}}


def physical(sess,backend):
    file=sess/f"journal.{backend}"
    if backend=="jsonl":
        data=file.read_bytes()
        require(data.endswith(b"\n"),"torn JSONL frame")
        return [(None,None,line) for line in data.splitlines(keepends=True)]
    # A private, quiesced database; include committed WAL if present. Never
    # silently ignore suffix frames via immutable SQLite for legacy input.
    with closing(sqlite3.connect(file.as_uri()+"?mode=ro",uri=True,timeout=1)) as db:
        db.execute("BEGIN")
        require(db.execute("PRAGMA quick_check").fetchall()==[("ok",)],"legacy SQLite consistency")
        return db.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence").fetchall()


def stable_prefix_hash(rows):
    h=hashlib.sha256()
    for seq,id_,body in rows:
        if seq is not None:
            h.update(("\0"+str(seq)+":"+id_+"\0").encode())
        if isinstance(body,str): body=body.encode()
        h.update(len(body).to_bytes(8,"big"))
        h.update(body)
    return h.hexdigest()


def storage_contents(sess,backend):
    names=[f"journal.{backend}"]
    if backend=="sqlite":
        names.extend(("journal.sqlite-journal","journal.sqlite-wal"))
    return {f:file_sha(sess/f) for f in names if (sess/f).exists() and (sess/f).stat().st_size}


def canonical_record(r,kind,payload):
    if kind=="hook_invoked" and "encoding" in payload:
        trace=payload["trace"]
        require(payload["encoding"]=="shared_hook_messages_v1" and payload["unchanged_output"] is True and
                not payload["messages"] and not payload["references"] and trace["output"] is None and
                trace["input"]["event"]["event"]=="after_tool","unsupported compact fixture hook")
        payload={**trace,"output":trace["input"]["event"]}
    # SQLite and JSONL decode to the same JournalRecord, regardless of their
    # record encoding/compaction wrappers. Keep the original envelope and entry.
    return {**{k:v for k,v in r.items() if k not in ("kind","payload","entry")},
            "entry":{"kind":kind,"payload":payload}}


def materialized_fixture(root,dst,old_name,sid,workspace):
    # A materialized seed must contain exactly one stock schema21 session and
    # no indirections. Only a new private copy is writable in the test.
    [meta]=(root/"sessions").glob("*/*/session.json")
    seed=meta.parent
    value=json.loads(meta.read_bytes())
    require(value==dict(schema_version=4,session_id=sid,workspace_path=str(workspace),journal_schema_version=21),
            "materialized legacy metadata changed")
    require(seed.name==old_name,"materializer changed stock slot")
    require(seed.parent.name==str(workspace).strip("/").replace("/","|"),"materialized workspace key mismatch")
    paths=[meta,seed/"journal.sqlite",seed.parent/f".{seed.name}.storage-control.json"]
    snap={p:file_sha(p) for p in paths}
    require(not any((seed/name).exists() for name in ["journal.jsonl","journal.sqlite-wal","journal.sqlite-shm","journal.sqlite-journal"]),
            "fixture seed must be checkpointed SQLite, not live or JSONL")
    out=dst/seed.parent.name/seed.name
    out.mkdir(mode=0o700,parents=True)
    for path in paths:
        copy=(out if path.parent==seed else out.parent)/path.name
        shutil.copyfile(path,copy)
        require(file_sha(copy)==snap[path] and copy.stat().st_nlink==1 and not copy.samefile(path),"materialized seed alias")
    return out,snap


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for p in ("source-runs","materialized","run","cli","storage","reference","core-source"):
        parser.add_argument("--"+p,type=Path,required=True)
    a=parser.parse_args()
    for p in vars(a).values():
        require(p.is_absolute() and p.resolve()==p,"canonical explicit fixture paths required")
    require(not a.run.exists() and all(not a.run.is_relative_to(s) and not s.is_relative_to(a.run)
                for s in (a.source_runs,a.materialized)),"fresh isolated target required")
    pins={p:file_sha(p) for p in (a.cli,a.storage,a.reference,a.core_source/MODEL_REL,a.core_source/RUNTIME_REL)}
    for p,expected in ((a.cli,CORE),(a.storage,STORAGE),(a.reference,REF),(a.core_source/MODEL_REL,MODEL),(a.core_source/RUNTIME_REL,RUNTIME)):
        require(pins[p]==expected,"wrong fixture tool pin: "+p.name)
    a.run.mkdir(mode=0o700)
    results=[]
    for backend in ("jsonl","sqlite"):
        for scenario in ("cut","control"):
            name=f"{backend}-{scenario}"
            src=a.source_runs/(name+"-final")
            local=a.run/name
            local.mkdir(mode=0o700)
            old,old_receipt,protected,check=stage_old_fixture(src,local/"source-oracle",backend,scenario)
            check()
            sid=old_receipt["cold"]["session_id"]
            org_workspace=src/"project"
            # A byte-identical but inode-distinct read-only fixture workspace.
            # The new ordinary turn must not write a file at all.
            workspace=local/"workspace-shadow"
            workspace.mkdir(mode=0o700)
            shadow=workspace/"smoke.txt"
            shutil.copyfile(org_workspace/"smoke.txt",shadow)
            require(file_sha(shadow)==MARKER and shadow.stat().st_nlink==1 and not shadow.samefile(org_workspace/"smoke.txt"),"donor alias")
            sess,seed_pins=materialized_fixture(a.materialized/name,local/"sessions",old.name,sid,org_workspace)
            materialized_records=physical(sess,"sqlite")
            original_rows=read_rows(old,backend)
            projected=[canonical_record(row,k,p) for row,k,p in read_rows(sess,"sqlite")]
            raw_old=[canonical_record(row,k,p) for row,k,p in original_rows]
            require(projected==raw_old,"materialized database differs from canonical old typed rows")
            _, old_history_sha, _, _, _, typed_sha, old_messages=expected_select(original_rows,backend,scenario,old_receipt["cold"])
            outer_denied={str(src/"sessions"),str(src/"config.json"),str(src/"after_hook.py"),"/probe/source-oracle",str(a.materialized/name)}
            for p in ("evidence","home","tmp","cache","config","data","state"):
                (local/p).mkdir(mode=0o700)
            visible=str(Path("/probe")/sess.relative_to(local))
            save(local/"run-spec.json",dict(session=visible,session_id=sid,workspace=str(org_workspace),blocked=sorted(outer_denied)))
            save(local/"settings.json",settings("sqlite",sid))
            ns=["bwrap","--die-with-parent","--new-session","--unshare-pid","--ro-bind","/usr","/usr",
                "--symlink","usr/lib","/lib","--symlink","usr/lib64","/lib64","--symlink","usr/bin","/bin",
                "--dev","/dev","--proc","/proc","--tmpfs","/tmp","--bind",str(local),"/probe",
                "--ro-bind",str(workspace),str(org_workspace),"--ro-bind",str(a.cli),"/kit/cli",
                "--ro-bind",str(a.storage),"/kit/storage","--ro-bind",str(a.reference),"/kit/reference",
                "--ro-bind",str(a.core_source/MODEL_REL),"/kit/source/"+MODEL_REL,
                "--ro-bind",str(a.core_source/RUNTIME_REL),"/kit/source/"+RUNTIME_REL,
                "--ro-bind",str(Path(__file__).resolve().with_name("run_private_resume.py")),"/kit/run.py",
                "--chdir","/probe","--clearenv","--","/usr/bin/python3","-B","/kit/run.py"]
            # The case root is initially bound so ordinary Core can append to
            # sessions. Cover the independent read-only source-oracle copy
            # inside it with an empty mode0700 mount before any ordinary launch.
            empty=local/"empty-oracle"
            empty.mkdir(mode=0o700)
            mount=ns.index("--chdir")
            ns[mount:mount]=["--ro-bind",str(empty),"/probe/source-oracle"]
            spec_file=local/"run-spec.json"
            d=json.loads(spec_file.read_bytes())
            d["blocked"].remove("/probe/source-oracle")
            d["blocked"].extend(str(Path("/probe")/z.relative_to(local)) for z,_ in protected.values())
            spec_file.write_text(json.dumps(d))
            evidence=local/"evidence"
            def launch(phase):
                r=subprocess.run(ns+[phase],stdin=subprocess.DEVNULL,text=True,capture_output=True,timeout=32)
                server=evidence/(phase+".server.log")
                require(r.returncode==0,r.stderr[:4200]+(server.read_text()[-2600:] if server.exists() else ""))
                return json.loads(r.stdout)
            def load(name):
                return json.loads((evidence/(name+".json")).read_bytes())
            start_mark=(shadow.stat().st_ino,shadow.stat().st_mtime_ns)
            launch("send")
            records_after=physical(sess,"sqlite")
            require(records_after[:len(materialized_records)]==materialized_records,"destination physical prefix changed while writing new turn")
            after=read_rows(sess,"sqlite")
            require([canonical_record(row,k,p) for row,k,p in after[:len(original_rows)]]==raw_old,
                    "writing the new turn changed imported legacy typed prefix")
            suffix=after[len(original_rows):]
            require(all(row["session_id"]==sid for row,_,_ in after),"new UUID in copied legacy journal")
            ids={r["record_id"] for r,_,_ in original_rows}
            require(not ids.intersection(r["record_id"] for r,_,_ in suffix),"source record ID reused")
            opens=[(r,p) for r,k,p in suffix if k=="turn_opened"]
            require(len(opens)==1,"extra or missing new turn")
            [(new_turn,task)]=opens
            require(task["task"]["text"]==INTRO,"different new turn")
            new_turn_id=new_turn["turn_id"]
            new_tail=[k for r,k,_ in suffix if r["turn_id"]==new_turn_id]
            settlements=[p for r,k,p in suffix if k=="turn_settled" and r["turn_id"]==new_turn_id]
            require(len(settlements)==1 and settlements[0]["status"]=="success" and settlements[0]["output"]["text"]==REPLY,
                    "new text turn did not settle once")
            require(new_tail.count("model_request_recorded")==new_tail.count("model_response_recorded")==1,
                    "new turn did not make exactly one persisted model exchange")
            require(not any(k.startswith("tool_") or k=="subagent_session_bound_recorded" for _,k,_ in suffix),
                    "existing effect was repeated or extra effect / result was recorded")
            require(sum(k=="tool_effect_recorded" for _,k,_ in after)==1,"wrong physical effect count")
            require(file_sha(shadow)==MARKER and list(workspace.iterdir())==[shadow] and file_sha(org_workspace/"smoke.txt")==MARKER
                    and (shadow.stat().st_ino,shadow.stat().st_mtime_ns)==start_mark,
                    "source or duplicate effect marker changed")
            conv_before=load("send-before")["conversation"]
            conv=load("send-after")["conversation"]
            require(conv_before["messages"]==old_messages and conv_before["revision"]==old_receipt["cold"]["revision"]["history_revision"],"old visible conversation changed on startup")
            require(conv["messages"][:len(old_messages)]==old_messages and
                    [(m["role"],[p["payload"]["Text"]["text"] for p in m["parts"]]) for m in conv["messages"][-2:]]==[("User",[INTRO]),("Assistant",[REPLY])],
                    "old messages or one new text turn changed")
            require(conv["revision"]==conv_before["revision"]+2 and len(conv["messages"])==len(old_messages)+2,"wrong history revision/length for one new turn")
            stable_after=storage_contents(sess,"sqlite")
            reopen=launch("reopen")
            require(load("reopen-before")==load("send-after") and load("reopen-display")==load("send-display"),"cold reopened conversation/display differs")
            require(physical(sess,"sqlite")==records_after and storage_contents(sess,"sqlite")==stable_after,
                    "passive reopen changed copied journal")
            # Only the private copy is writable; prove original files still
            # match the historical fingerprints supplied by the other gate.
            require(all(file_sha(origin)==snap for origin,(_,snap) in protected.items()),"donor modified")
            require(all(file_sha(path)==digest for path,digest in seed_pins.items()),"read-only materialized seed modified")
            check()
            old_turn_ids={r["turn_id"] for r,_,_ in original_rows if r["turn_id"]}
            repairs=[k for r,k,_ in suffix if r["turn_id"] in old_turn_ids]
            require(not repairs and len(suffix)==8,"new read/turn should not append prior-turn repair rows or duplicate a turn")
            result=dict(source_backend=backend,destination_backend="sqlite",scenario=scenario,source_revision=old_receipt["cold"]["revision"]["history_revision"],
                        resume_revision=conv_before["revision"],final_revision=conv["revision"],
                        source_rows=len(original_rows),written_rows=len(suffix),prior_turn_rows_recovery=repairs,
                        writer_role="ordinary stock CLI and stock SQLite writer",same_session_uuid=True,original_donor_bytes_unchanged=True,only_private_copy_written=True,
                        imported_source_typed_prefix_exact=True,materialized_sqlite_physical_prefix_preserved_on_append=True,
                        materialized_prefix_sha256=stable_prefix_hash(materialized_records),
                        source_history_sha256=old_history_sha,source_typed_sha256=typed_sha,
                        one_new_successful_text_turn=True,stream_calls=reopen["model_streams"],added_tool_or_effect_rows=0,
                        marker_and_workspace_unchanged=True,cold_second_process_same_conversation_and_display=True,
                        passive_reopen_wrote_no_journal_rows=True,new_archive_writer_tested=False,activation_tested=False)
            results.append(result)
            print(json.dumps(result),flush=True)
    save(a.run/"results.json",results)


if __name__=="__main__":
    main()
