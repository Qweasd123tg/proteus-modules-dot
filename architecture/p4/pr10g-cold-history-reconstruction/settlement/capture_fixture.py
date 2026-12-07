#!/usr/bin/env python3
"""Synthetic DTO witness for root-settlement capture; never opens a real chat."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import uuid

SCOPE = uuid.UUID("74ad6b40-a8b3-41e0-a834-01e44c20ae41")
def id_for(k): return str(uuid.uuid5(SCOPE, k))
SESSION, EXEC, TURN, ROOT, CHILD = map(id_for, ["session", "execution", "turn", "root", "child"])
WORKER_PIN = "0e7f508f3695a9c76d10da707ffa7d3520aa563910214ec09d8fbe4fae029686"
OLD_PIN = "1292c7de6dd834ff4d5bf504c34fde953b2f31d056e103200a516d34efa0a591"

def encode(x, *, sort_keys=False):
    return json.dumps(x,ensure_ascii=False,separators=(",",":"),sort_keys=sort_keys,allow_nan=False).encode()
def sha(b): return hashlib.sha256(b).hexdigest()
def write(path, obj):
    with path.open("xb") as f: f.write(encode(obj)+b"\n")

def build(workspace):
    """No row came from a real log. Match the typed capture test's semantics."""
    def part(label, provenance, payload):
        return dict(part_id=id_for(label), provenance=provenance, scope="conversation", payload=payload)
    def msg(label, role, parts, call_id=None):
        return dict(id=id_for(label), role=role, phase=None, parts=parts, name=None, tool_call_id=call_id, metadata=None)
    def toolcall(cid):
        return dict(id=cid, name="fixture_probe", args={}, surface="function", raw_arguments=None)
    def result(cid, text):
        return dict(call_id=cid, ok=True, output=text, content=[], error=None, metadata={})
    root_call, child_call = toolcall("fixture-root-probe"), toolcall("fixture-child-probe")
    root_result = result(root_call["id"], "synthetic root result")
    child_result = result(child_call["id"], "synthetic child result")
    def binding(call, label):
        return dict(call_id=call["id"], execution_call=call,
                    message_id=id_for(f"{label}-msg"), part_id=id_for(f"{label}-part"))
    bind_root, bind_child = binding(root_call,"root-result"), binding(child_call,"child-result")
    history = [
        msg("user", "User", [part("user-part","user",{"Text":{"text":"synthetic read-only capture fixture"}})]),
        msg("assistant", "Assistant", [part("root-call-part","model",{"ToolCall":{"call":root_call}}),
                                       part("child-call-part","model",{"ToolCall":{"call":child_call}})]),
    ]
    for label, result_body, expected in [("root", root_result, bind_root), ("child", child_result, bind_child)]:
        presented = msg(f"{label}-result-msg", "Tool", [
            part(f"{label}-result-part", "tool", {"ToolResult":{"result":result_body}})
        ], result_body["call_id"])
        assert (presented["id"], presented["parts"][0]["part_id"]) == (expected["message_id"], expected["part_id"])
        if label == "root": root_message = presented
    rows=[]
    def row(kind, payload, *, thread=ROOT, execution=EXEC, seq=None):
        seq = seq or len(rows)+1
        return dict(schema_version=21, record_id=id_for(f"row-{seq}"), session_seq=seq, timestamp_ms=0,
                    session_id=SESSION, execution_id=execution, thread_id=thread, turn_id=TURN,
                    entry=dict(kind=kind,payload=payload))
    rows.append(row("turn_opened",dict(task={"text":"synthetic capture fixture","cwd":str(workspace)},
                                      intent=None, base_history_revision=0, module_epoch=0, config_snapshot={})))
    rows.append(row("history_mutated",dict(previous_revision=0,new_revision=1,mutation="checkpoint",
                                           messages=history,compaction=None,tool_results=[bind_root,bind_child]),execution=None))
    for thread,call in ((ROOT,root_call),(CHILD,child_call)):
        rows.append(row("tool_call_recorded",dict(call=call,phase={"phase":"requested","owner":{"owner":"workflow"}}),thread=thread))
        rows.append(row("tool_call_recorded",dict(call=call,phase={"phase":"resolved","resolution":{"decision":"allowed"}}),thread=thread))
    rows.append(row("tool_effect_recorded",dict(result=child_result),thread=CHILD))
    rows.append(row("tool_effect_recorded",dict(result=root_result)))
    settle_payload = dict(status="canceled", output=None, error="synthetic root cancellation after effect")
    settle = row("turn_settled",settle_payload,execution=None)
    late = row("tool_result_recorded",dict(result=child_result),thread=CHILD,seq=10)
    # Outcome matches in status/error/output but not canonical content.
    changed = child_result | {"content":[{"type":"text","text":"changed outcome"}]}
    bad_late = row("tool_result_recorded",dict(result=changed),thread=CHILD,seq=10)
    wrong = row("turn_settled",settle_payload,thread=CHILD,execution=None)
    return dict(open=rows, settled=rows+[settle], late=rows+[settle,late],
                bad_late=rows+[settle,bad_late], wrong_root=rows+[wrong]), history, root_message

def journal(dirpath, backend, rows, workspace):
    dirpath.mkdir(mode=0o700,parents=True)
    write(dirpath/"session.json",dict(schema_version=4,session_id=SESSION,workspace_path=str(workspace),journal_schema_version=21))
    path=dirpath/f"journal.{backend}"
    if backend=="jsonl":
        with path.open("xb") as f:
            for r in rows:
                f.write(encode({k:v for k,v in r.items() if k!="entry"} | dict(
                    kind=r["entry"]["kind"],payload=dict(storage="inline",value=r["entry"]["payload"])))+b"\n")
    else:
        assert not path.exists()
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""CREATE TABLE journal_identity (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1), schema_version INTEGER NOT NULL, session_id TEXT NOT NULL
            );
            CREATE TABLE journal (
                sequence INTEGER PRIMARY KEY CHECK(sequence>0), record_id TEXT UNIQUE NOT NULL, payload BLOB NOT NULL
            );""")
            db.execute("INSERT INTO journal_identity VALUES(1,21,?)",(SESSION,))
            db.executemany("INSERT INTO journal VALUES(?,?,?)",
                           [(r["session_seq"],r["record_id"],encode(r)) for r in rows])
            db.commit()
    return path

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for flag in ("old", "storage", "work"): cli.add_argument("--"+flag,required=True,type=Path)
    args=cli.parse_args()
    old, storage = (getattr(args,f).resolve(strict=True) for f in ("old","storage"))
    assert sha(old.read_bytes())==OLD_PIN and sha(storage.read_bytes())==WORKER_PIN
    work=args.work.resolve()
    assert shutil.disk_usage(work.parent).free>=2**31 and shutil.disk_usage("/tmp").free>=562036736
    work.mkdir(mode=0o700)
    project=work/"project"
    project.mkdir(mode=0o700)
    fixtures, prefix, root_message=build(project)
    project_key=str(project).strip("/").replace("/","|")
    complete=prefix+[root_message]
    def history_hash(msgs):
        return sha(b"".join(hashlib.sha256(encode(msg)).digest() for msg in msgs))
    summary=dict(schema="proteus-pr10g-synthetic-capture/v0",old_host_sha256=OLD_PIN,
                 storage_sha256=WORKER_PIN,synthetic_inputs_only=True,results={})
    selected={}
    for case, rows in fixtures.items():
        selected[case]={}
        for backend in ("jsonl","sqlite"):
            base=work/f"{backend}-{case}"
            session=base/"sessions"/project_key/f"{uuid.UUID(SESSION).int % 10_000_000_000:010d}"
            path=journal(session,backend,rows,project)
            before=sha(path.read_bytes())
            export=base/"ordered.json"
            output=subprocess.run(
                [old,backend,storage,session,"--stage-ordered-facts-preview",export],
                env={"PATH":"/usr/bin:/bin","HOME":str(work),"LC_ALL":"C","TZ":"UTC"},
                cwd=project,stdin=subprocess.DEVNULL,capture_output=True,timeout=12,check=False)
            (base/"preflight.stdout").write_bytes(output.stdout)
            (base/"preflight.stderr").write_bytes(output.stderr)
            assert sha(path.read_bytes())==before, (backend,case,"journal changed")
            if case in ("bad_late","wrong_root"):
                assert output.returncode==1 and not output.stdout and not export.exists(), (backend,case,output)
                token=(b"changed its actual status/error/content" if case=="bad_late" else b"root lifecycle changed thread_id")
                assert token in output.stderr,(backend,case,output.stderr)
                selected[case][backend]=dict(rejected=True,expected_error=token.decode())
                continue
            assert output.returncode==0, (backend,case,output.stderr)
            report=json.loads(output.stdout)
            revision=1 if case=="open" else 2
            history=prefix if case=="open" else complete
            assert report["revision"]==dict(session_seq=len(rows),history_revision=revision), (case,report)
            assert report["history_messages"]==len(history)
            assert report["ordered_history_sha256"]==history_hash(history), (case,report["ordered_history_sha256"],history_hash(history))
            counts=report["record_counts"]
            assert counts["tool_effect"]==2 and counts.get("tool_result",0)==int(case=="late")
            assert counts.get("turn_settled",0)==int(case!="open")
            staged=json.loads(export.read_bytes())
            assert staged["manifest"]["typed_records_sha256"]==report["typed_records_sha256"]
            assert staged["manifest"]["complete_session"] is False
            assert len(staged["rows"])==len(rows)
            assert staged["rows"][6]["thread_id"]==CHILD and staged["rows"][7]["thread_id"]==ROOT
            assert len(staged["rows"][1]["payload"]["bindings"])==2
            selected[case][backend]=dict(journal_rows=len(rows), raw_effects=2,
                 physical_tool_results=counts.get("tool_result",0),root_settlements=counts.get("turn_settled",0),
                 materialized_history_messages=len(history),history_revision=revision,
                 transcript_sha256=history_hash(history),typed_records_sha256=report["typed_records_sha256"],
                 old_export_sha256=sha(export.read_bytes()))
        assert selected[case]["jsonl"]==selected[case]["sqlite"], (case,selected[case])
        summary["results"][case]=selected[case]["jsonl"]
    assert summary["results"]["settled"]["transcript_sha256"]==summary["results"]["late"]["transcript_sha256"]
    assert summary["results"]["open"]["transcript_sha256"]!=summary["results"]["settled"]["transcript_sha256"]
    write(work/"result.json",summary)
    print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
