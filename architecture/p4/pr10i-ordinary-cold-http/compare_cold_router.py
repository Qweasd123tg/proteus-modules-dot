"""Compare actual protected in-process Core HTTP router vs stock HTTP on four donors.

The candidate uses the test-only empty-router state with one read-only storage
module, no resident session/server, no socket and no listening HTTP daemon.
Every returned body is compared with its exact stock HTTP JSON response.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from unified_source_oracle import encode,expected_select,file_sha,read_rows,require,stage_old_fixture

TEST = "app_server::http::tests::cold_archive::cold_archive_ordinary_http_read"
MARKER = "PROTEUS_ARCHIVE_HTTP_RESULT "
BASELINE_SHA = "78357f28dedc6d92f2acc47cfdcccf95610fbeb923457004f05a1bd56f2c13ce"


def sha_json(obj):
    return hashlib.sha256(encode(obj,sort_keys=True)).hexdigest()


def load(file):
    return json.loads(file.read_bytes())


def save(file,value):
    with file.open("x") as f:
        json.dump(value,f,indent=2,ensure_ascii=False)
        f.write("\n")


def make_config(worker,db,receipt,pin,workspace,session):
    # No provider, workflow or policy is initialized by the empty router. The
    # selected module handles only approved read-only storage operations.
    module="archive-readonly"
    component={"command":"/usr/bin/python3",
               "args":["-B","/kit/storage.py",worker,db,receipt,pin,"/probe",workspace,session],
               "exports":{"session_storage":{module:{}}},
               "transport":{"max_frame_bytes":134217728}}
    return {"modules":{"session_storage":module},
            "agent_control":{"surface":"none"},"tools":{"enabled":[]},"components":{module:component}}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("source-runs","baseline","run","test-binary","worker","extractor","carriers","receipt-manifest"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--expected-baseline-sha",default=BASELINE_SHA,help="independent SHA-256 of exact legacy HTTP baseline results.json")
    a=p.parse_args()
    for path in (value for value in vars(a).values() if isinstance(value,Path)):
        require(path.is_absolute() and path==path.resolve(),"canonical absolute paths required")
    require(not a.run.exists() and not a.run.is_relative_to(a.source_runs) and not a.source_runs.is_relative_to(a.run),"fresh run outside old donors required")
    require(file_sha(a.baseline/"results.json")==a.expected_baseline_sha,"unknown baseline receipt")
    baseline={f"{r['backend']}-{r['scenario']}":r for r in load(a.baseline/"results.json")}
    archive_receipts={r["case"]:r for r in load(a.receipt_manifest)}
    tested={k:file_sha(f) for k,f in (("native_router_libtest",a.test_binary),("archive_adapter",a.worker),("native_extractor",a.extractor))}
    results=[]
    a.run.mkdir(mode=0o700)
    for b in ("jsonl","sqlite"):
        for which in ("cut","control"):
            case=f"{b}-{which}"
            src=a.source_runs/(case+"-final")
            root=a.run/case
            root.mkdir(mode=0o700)
            old_fixture,report,_,check=stage_old_fixture(src,root/"source-oracle",b,which)
            rows=read_rows(old_fixture,b)
            _,history_sha,n,_,_,source_sha,messages=expected_select(rows,b,which,report["cold"])
            expected_seq, expected_rev=report["cold"]["revision"]["session_seq"],report["cold"]["revision"]["history_revision"]
            baseline_convo=a.baseline/case/"evidence"/"conversation.json"
            baseline_hist=a.baseline/case/"evidence"/"history.json"
            expected_convo,expected_hist=load(baseline_convo),load(baseline_hist)
            require(sha_json(expected_convo)==baseline[case]["conversation_response_sha256"] and
                    sha_json(expected_hist)==baseline[case]["history_response_sha256"] and
                    expected_convo["conversation"]["messages"]==messages,
                    "wrong corresponding stock HTTP A evidence")
            visible=root/"candidate-ui"
            visible.mkdir(mode=0o700)
            session=Path("/probe")/"sessions"/old_fixture.parent.name/old_fixture.name
            local_session=visible/session.relative_to("/probe")
            local_session.mkdir(mode=0o700,parents=True)
            working=visible/"project"
            working.mkdir(mode=0o700)
            foreign=visible/"unrelated-empty-session"
            foreign.mkdir(mode=0o700)
            stage_dir=visible/"carrier"
            stage_dir.mkdir(mode=0o700)
            carrier=a.carriers/case
            database=carrier/"stage.sqlite"
            receipt=carrier/"receipt.json"
            pin=file_sha(receipt)
            db_pin=file_sha(database)
            anchor=archive_receipts[case]
            require(pin==anchor["receipt_sha256"] and source_sha==anchor["ordered_source_hash"] and len(rows)==anchor["rows"],
                    "supplied compatibility carrier does not match separately accepted source/receipt")
            db_copy=stage_dir/"staged.sqlite"
            receipt_copy=stage_dir/"receipt.json"
            shutil.copyfile(database,db_copy)
            shutil.copyfile(receipt,receipt_copy)
            require(file_sha(db_copy)==db_pin and file_sha(receipt_copy)==pin,"carrier copy differs")
            seal=load(receipt_copy)["seal_sha256"]
            original_workspace=str(src/"project")
            cfg=make_config("/kit/extractor","/kit/carrier/staged.sqlite","/kit/carrier/receipt.json",pin,original_workspace,str(session))
            save(visible/"settings.json",cfg)
            def run():
                return subprocess.run([
                  "bwrap","--die-with-parent","--new-session","--unshare-pid",
                  "--ro-bind","/usr","/usr","--symlink","usr/lib","/lib","--symlink","usr/lib64","/lib64","--symlink","usr/bin","/bin",
                  "--dev","/dev","--proc","/proc","--tmpfs","/tmp","--dir",original_workspace,
                  "--ro-bind",str(visible),"/probe","--ro-bind",str(stage_dir),"/kit/carrier",
                  "--ro-bind",str(a.worker),"/kit/storage.py","--ro-bind",str(a.extractor),"/kit/extractor",
                  "--ro-bind",str(a.test_binary),"/kit/router-libtest","--chdir","/probe","--clearenv",
                  "--setenv","PATH","/usr/bin","--setenv","HOME","/probe","--setenv","TMPDIR","/tmp",
                  "--setenv","PROTEUS_ARCHIVE_HTTP_CONFIG","/probe/settings.json","--setenv","PROTEUS_ARCHIVE_HTTP_CWD","/probe/project",
                  "--setenv","PROTEUS_ARCHIVE_HTTP_SESSION",str(session),
                  "--","/bin/sh","-ec",
                  'for p in "$1" "$2" "$3" "$4" "$5"; do test ! -e "$p"; done; shift 5; exec /kit/router-libtest --ignored --exact "$1" --nocapture',
                  "isolated-router",str(src/"sessions"),str(src/"project"/"smoke.txt"),str(old_fixture),"/kit/cli","/kit/storage",TEST],
                  capture_output=True,text=True,stdin=subprocess.DEVNULL,timeout=35)
            r=run()
            require(r.returncode==0,r.stderr[:4000]+"\n"+r.stdout[-3000:])
            found=[line.partition(MARKER)[2] for line in r.stdout.splitlines() if MARKER in line]
            require(len(found)==1,"native libtest did not emit exactly one observation")
            result=json.loads(found[0])
            require(result["conversation"]==expected_convo,"complete /conversation JSON differs between stock HTTP and routing witness")
            require(result["history"]==expected_hist,"complete /history display JSON differs between stock HTTP and routing witness")
            [tool_display]=[line["tool"] for line in result["history"] if line["tool"] is not None]
            require(tool_display["status"]=="done" and tool_display["result"]=="added smoke.txt","expected independently recorded physical effect in old tool display")
            has_presented=any("ToolResult" in part["payload"] for msg in result["conversation"]["conversation"]["messages"] for part in msg["parts"])
            require(has_presented==(which=="control"),"observer conflated effect display and canonical presentation")
            expected_status={"no_auth":401,"foreign_origin":403,"foreign_path":400}
            require(result["status"]=={"conversation":expected_status,"history":expected_status} and result["resident_server_count"]==0,
                    "native read boundary/auth/origin/foreign path check")
            # Native wire hashes check the untouched response bodies in addition
            # to semantic JSON equality after parsing.
            body_equal={}
            for name,path in (("conversation",baseline_convo),("history",baseline_hist)):
                key=name+"_body_sha256"
                require(result[key]==file_sha(path),"actual serialized router body differs from stock loopback")
                body_equal[name]=True
            require(file_sha(db_copy)==db_pin and file_sha(receipt_copy)==pin and not list(local_session.iterdir()),
                    "router changed copied stage or materialized the opaque locator")
            check()
            row={"backend":b,"scenario":which,"stock_loopback_baseline":True,"in_process_native_router_candidate":True,
                 "candidate_daemon_started":False,"old_source_inaccessible":True,"full_conversation_equal":True,
                 "full_history_display_equal":True,"same_model_context":True,"canonical_count":n,
                 "model_context_observations":len(expected_convo["conversation"]["model_context"]),
                 "history_display_count":len(expected_hist),"tool_display_reports_done":True,"canonical_tool_result_present":has_presented,"canonical_revision":expected_rev,"source_row_boundary":expected_seq,
                 "canonical_history_sha256":history_sha,"byte_identical_body":body_equal,"http_body_sha256":{k:result[k+"_body_sha256"] for k in body_equal},"physical_archive_seal":seal,
                 "archive_original_and_oracle_bytes_unchanged":True,"binary_and_adapter_sha256":tested}
            # Include the actual route's harmless metadata, not the raw
            # historical response text/private paths or fixture read envelopes.
            metadata={k:v for k,v in result.items() if k not in ("conversation","history","conversation_body_sha256","history_body_sha256")}
            row["router_meta"]=metadata
            results.append(row)
            print(json.dumps(row),flush=True)
    save(a.run/"results.json",results)


if __name__=="__main__":
    main()
