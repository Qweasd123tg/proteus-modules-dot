#!/usr/bin/env python3
"""Build/check synthetic private conversation/v1 fixtures. No live profile or direct database edits.

create writes only a NEW output root. admit only for a disposable seed instance (its
worker can update derived caches); do NOT run it in a timed profile or a user's session.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import uuid


CASES = { # turns, exact bytes per user body, presence of hosted cards
    "mixed6": (48, 131072, True), "mixed16": (128, 131072, True),
    "plain16": (128, 131072, False), "short": (128, 100, True),
}
CAP = 32 * 1024**2
PRIVATE = ".mix62-synthetic-root"
NAMESPACE = uuid.UUID("6afaaa5c-e41d-4c59-84af-c7d44cae31ed")


def ident(variant, key):
    return str(uuid.uuid5(NAMESPACE, variant + "/" + str(key)))


def messages(case, i):
    _, length, with_card = CASES[case]
    # ASCII avoids ambiguity between encoded text length and scalar count.
    atom = hashlib.sha256(f"Mix62:{i}".encode()).hexdigest()
    data = (atom * ((length + len(atom) - 1) // len(atom)))[:length]
    def row(slot, role, payload):
        return {"id":ident(case,f"{i}:row:{slot}"),"role":role,"name":None,
                "phase":None,"tool_call_id":None,"metadata":None,
                "parts":[{"part_id":ident(case,f"{i}:part:{slot}"),
                          "provenance":"user" if role=="User" else "model",
                          "scope":"conversation","payload":payload}]}
    rows=[row("user","User",{"Text":{"text":data}}),
          row("assistant","Assistant",{"Text":{"text":f"ack {i}"}})]
    if with_card:
        rows.append(row("hosted","Assistant",{"HostedToolActivity":{"activity":{
            "kind":"web_search","id":f"card{i}","status":{"state":"completed"},
            "action":{"type":"search","queries":[],"sources":[]}}}}))
    return rows


def paths(root):
    # No host credentials or XDG homes in the storage child.
    env = {k:os.environ[k] for k in ("PATH","LANG","LC_ALL","TZ","LD_LIBRARY_PATH") if k in os.environ}
    for key, name in [("HOME","home"),("XDG_CONFIG_HOME","xdg_config"),("XDG_CACHE_HOME","xdg_cache"),
                      ("XDG_DATA_HOME","xdg_data"),("XDG_STATE_HOME","xdg_state"),("PROTEUS_HOME","runtime"),
                      ("PROTEUS_CONFIG_HOME","config"),("TMPDIR","tmp")]:
        path = root / name
        path.mkdir(exist_ok=True, mode=0o700)
        env[key] = str(path)
    return env


def check_binary(file):
    file = file.resolve(strict=True)
    if not file.is_file() or not os.access(file,os.X_OK):
        raise ValueError("requested binary is not executable")
    return file


def rpc_init(worker, case):
    worker.rpc("initialize", {"protocol_version":"proteus.component/v1", "component_id":"mixed-history-fixture",
               "exports":[{"slot":"session_storage","module_id":"conversation","contract_version":"v1",
                           "composition":"select_one","module_config":{},
                           "host_features":["compact_commit_ack","display_projection","display_tail"]}]})


def create(args, seed, profile):
    root=args.output.resolve()
    root.mkdir(mode=0o700,parents=True,exist_ok=False)
    (root/PRIVATE).write_text(args.case)
    work = root/"workspace"
    work.mkdir(mode=0o700)
    environ=paths(root)
    turns, per_owner, hosted = CASES[args.case]
    with seed.Storage(args.storage,environ,work) as worker:
        rpc_init(worker,args.case)
        d=worker.execute("create",config_root=str(root/"config"),workspace_path=str(work),
                         session_id=ident(args.case,"session"),parent_session_id=None)["descriptor"]
        session=d["session"]
        loc=Path(d["local_path"]).resolve(strict=True)
        if not loc.is_relative_to((root/"config").resolve(strict=True)):
            raise ValueError("worker returned an unexpected session path")
        w=worker.execute("acquire_writer",session=session)
        lease,rev=w["lease"],w["revision"]
        for i in range(turns):
            old=rev["history_revision"]
            if old!=i:
                raise ValueError("unexpected seed revision")
            rows=messages(args.case,i)
            c={"lease":lease,"operation_id":ident(args.case,"op:"+str(i)),"expected":rev,
               "timestamp_ms":1700000000000+i,
               "attribution":{"execution_id":None,"thread_id":ident(args.case,"thread"),"turn_id":None},
               "entry":{"kind":"history_mutated","payload":{"previous_revision":old,"new_revision":old+1,
                        "mutation":"append","messages":rows,"compaction":None,"tool_results":[]}}}
            ack=worker.execute("commit",commit=c)
            if ack["result"]=="committed":
                rev=ack["ack"]["revision"]
            elif ack["result"]=="committed_unchanged":
                rev=ack["revision"]
            else:
                raise ValueError("unexpected commit ACK")
        if rev!={"history_revision":turns,"session_seq":turns}:
            raise ValueError("incomplete native seed")
        if worker.execute("release_writer",lease=lease)["result"]!="done":
            raise ValueError("writer release failed")
    text=profile(args.reference,1,args.storage)
    # Pinned history-scale profile still names the legacy jsonl export. Replace
    # only those two selectors; the real pinned storage binary selects conversation.
    for old,new in [('session_storage = "jsonl"','session_storage = "conversation"'),
                    ('exports.session_storage.jsonl','exports.session_storage.conversation'),
                    ('enabled = ["read_file"]','enabled = []'),
                    ('path = ".proteus/events.jsonl"','path = '+json.dumps(str(root/"events.jsonl")))]:
        if text.count(old)!=1: raise ValueError("unsupported fixture template; inspect the new base")
        text=text.replace(old,new)
    config=root/"config"/"configs"/"mix.toml"
    config.parent.mkdir(mode=0o700,exist_ok=True)
    config.write_text(text)
    result={"case":args.case,"session":session,"session_dir":str(loc),"revision":rev,
            "workspace":str(work),"expected_canonical":turns*(2+int(hosted)),
            "eligible_rows_expected":turns if hosted and per_owner>=8192 else 0,
            "target_user_bytes":turns*per_owner,"config":str(config)}
    (root/"case.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ("case","expected_canonical","target_user_bytes")}))


def admit(args, seed):
    root=args.output.resolve(strict=True)
    case=(root/PRIVATE).read_text()
    data=json.loads((root/"case.json").read_text())
    if case not in CASES or case!=args.case or case!=data["case"] or data["workspace"]!=str(root/"workspace"):
        raise ValueError("expected a synthetic fixture at its original isolated path")
    # The pinned helper's normal 10 MiB cap is for short fixture replies. This
    # controller-side bound allows a full, lawful <=32 MiB projection envelope.
    # Backend contract and 128 MiB stock configured component transport remain unchanged.
    seed.MAX_REPLY=CAP+1024**2
    with seed.Storage(args.storage,paths(root),root/"workspace") as worker:
        rpc_init(worker,case)
        resp=worker.execute("open_display_snapshot",session=data["session"])
        proj=resp.get("projection") if resp.get("result")=="display_snapshot" else None
        if not isinstance(proj,dict):
            raise ValueError("storage declined the display state; not a native admitted positive")
        snap=proj["snapshot"]
        try:
            state=proj["state"]; rows=state["conversation"]["messages"]
            if snap["revision"]!=data["revision"] or state["conversation"]["revision"]!=snap["revision"] or len(rows)!=data["expected_canonical"]:
                raise ValueError("wrong production display state")
            turns,each,hosted=CASES[case]
            idx=0
            for i in range(turns):
                for expected in messages(case,i):
                    actual=rows[idx];idx+=1
                    if (actual["id"],actual["role"],actual["parts"])!=(expected["id"],expected["role"],expected["parts"]):
                        raise ValueError("storage changed canonical identity, role or payload")
            encoded=seed.encoded(state)
            if not len(encoded)<CAP:
                raise ValueError("encoded projection exceeds positive-fixture margin")
            receipt={"case":case,"snapshot_admitted":True,"canonical_rows":idx,
                     "encoded_state_bytes":len(encoded),"encoded_limit_bytes":CAP,
                     "eligible_user_bytes":turns*each if hosted and each>=8192 else 0,
                     "canonical_rows_sha256":seed.digest(seed.encoded(rows)),"not_a_timed_run":True}
        finally:
            result=worker.execute("release_snapshot",snapshot=snap)
            if result["result"]!="done": raise ValueError("snapshot release failed")
    (root/"admission.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation",choices=["create","admit"])
    p.add_argument("--core",type=Path,required=True,help="pinned Core checkout")
    p.add_argument("--storage",type=Path,required=True)
    p.add_argument("--reference",type=Path,help="local fake reference executable for create")
    p.add_argument("--output",type=Path,required=True);p.add_argument("--case",choices=CASES,default="mixed16")
    a=p.parse_args(); a.storage=check_binary(a.storage)
    if a.operation=="create":
        if not a.reference: p.error("create needs --reference")
        a.reference=check_binary(a.reference)
    core=a.core.resolve(strict=True)
    sys.path[:0]=[str(core/"scripts"),str(core/"examples/performance/history-scale")]
    import history_bench_seed as seed
    from fixtures import profile
    if a.operation=="create": create(a,seed,profile)
    else: admit(a,seed)


if __name__=="__main__": main()
