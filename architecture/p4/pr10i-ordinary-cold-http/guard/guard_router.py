#!/usr/bin/env python3
"""Read-only archive refusal through the real HTTP router, with synthetic data.

No HTTP listener, live session, model, tool executable, or original journal.
"""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess

TEST = "app_server::http::tests::cold_archive::cold_archive_ordinary_http_read"
MARKER = b"PROTEUS_ARCHIVE_HTTP_RESULT "
CASE_TOKEN = b"archive fixture rejected: "
COMMON=["/usr/bin/bwrap","--die-with-parent","--dev","/dev","--proc","/proc"]
def digest(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def save(path,value):
    with path.open("x",encoding="utf-8") as f:
        json.dump(value,f,ensure_ascii=False,separators=(",",":"))
        f.write("\n")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for tag in ("native","adapter","stage","db","receipt"):
        p.add_argument("--"+tag,required=True,type=Path)
        p.add_argument(f"--{tag}-sha",required=True)
    p.add_argument("--work",required=True,type=Path)
    a=p.parse_args()
    pins={}
    for tag in ("native","adapter","stage","db","receipt"):
        path=getattr(a,tag).resolve(strict=True)
        assert digest(path)==getattr(a,f"{tag}_sha"),tag
        setattr(a,tag,path)
        pins[tag]=digest(path)
    work=a.work.resolve()
    work.mkdir(mode=0o700)
    assert not any(getattr(a,t).is_relative_to(work) for t in pins)
    assert shutil.disk_usage(work).free>=2**31
    assert shutil.disk_usage("/tmp").free>=562036736
    original=json.loads(a.receipt.read_bytes())
    assert not original["source_manifest"]["complete_session"]
    assert original["source_manifest"]["legacy_records_included"] is True

    def fresh(label, db=True, receipt=True):
        root=work/label
        root.mkdir(mode=0o700)
        for d in ("fixture","evidence","logical","logical/config","logical/config/archive","logical/project"):
            (root/d).mkdir(mode=0o700)
        if db: shutil.copyfile(a.db,root/"fixture/archive.sqlite")
        if receipt: shutil.copyfile(a.receipt,root/"fixture/receipt.json")
        return root

    def names(root):
        return sorted(str(x.relative_to(root)) for x in root.rglob("*"))

    def actual(root,pin,*,failure=None):
        # The exact in-process router test only needs AppConfig+read service.
        # A fresh namespace does not contain the original fixture or even
        # executables for the normal app/model/workflow/provider.
        logical=root/"logical"
        cfg={"modules":{"session_storage":"archive-readonly"},
             "agent_control":{"surface":"none"},"tools":{"enabled":[]},
             "components":{"archive-readonly":{
                "command":"/usr/bin/sh",
                # The native host drains and discards worker stderr; route the
                # exact adapter's stderr into this private evidence folder.
                "args":["-ec",'exec /usr/bin/python3 -B /kit/compat.py "$@" 2>>/evidence/worker.stderr',
                        "synthetic-archive","/kit/extractor","/carrier/archive.sqlite",
                        "/carrier/receipt.json",pin,"/probe/config","/probe/project","/probe/config/archive"],
                "exports":{"session_storage":{"archive-readonly":{}}},
                "transport":{"max_frame_bytes":134217728},
             }}}
        save(logical/"settings.json",cfg)
        logical_before=names(logical)
        input_before={str(x.relative_to(root)):digest(x) for x in (root/"fixture").rglob("*") if x.is_file()}
        cmd=COMMON+["--new-session","--unshare-pid","--ro-bind","/usr","/usr",
            "--symlink","usr/lib","/lib","--symlink","usr/lib64","/lib64","--symlink","usr/bin","/bin",
            "--tmpfs","/tmp","--bind",str(logical),"/probe","--bind",str(root/"evidence"),"/evidence",
            "--ro-bind",str(root/"fixture"),"/carrier",
            "--ro-bind",str(a.native),"/kit/test","--ro-bind",str(a.adapter),"/kit/compat.py",
            "--ro-bind",str(a.stage),"/kit/extractor","--chdir","/probe","--clearenv",
            "--setenv","PATH","/usr/bin",
            "--setenv","PROTEUS_ARCHIVE_HTTP_CONFIG","/probe/settings.json",
            "--setenv","PROTEUS_ARCHIVE_HTTP_CWD","/probe/project",
            "--setenv","PROTEUS_ARCHIVE_HTTP_SESSION","/probe/config/archive",
            "--setenv","RUST_BACKTRACE","0","--","/kit/test","--ignored","--exact",TEST,"--nocapture"]
        x=subprocess.run(cmd,stdin=subprocess.DEVNULL,capture_output=True,timeout=20,check=False)
        (root/"native.stdout").write_bytes(x.stdout)
        (root/"native.stderr").write_bytes(x.stderr)
        xall=x.stdout+b"\n"+x.stderr
        assert b"running 1 test" in x.stdout and b"test "+TEST.encode() in x.stdout,(root,xall[-2800:])
        new_paths=names(logical)
        assert new_paths==logical_before,(root,logical_before,new_paths)
        assert all(digest(root/p)==h for p,h in input_before.items())
        assert sorted(str(x.relative_to(root)) for x in (root/"fixture").rglob("*") if x.is_file())==sorted(input_before)
        if failure is None:
            assert x.returncode==0,xall[-2800:]
            line,=[l for l in x.stdout.splitlines() if MARKER in l]
            report=json.loads(line.split(MARKER,1)[1])
            assert report["resident_server_count"]==0 and report["status"] == {
                route:{"no_auth":401,"foreign_origin":403,"foreign_path":400}
                for route in ("conversation","history")}
            return report["status"]
        assert x.returncode==101 and MARKER not in xall,(root,x.returncode,xall[-2800:])
        assert b"test result: FAILED. 0 passed; 1 failed" in x.stdout
        # Ensure the fault caused the expected archive refusal, not an absent
        # component, unsupported route, unrelated config, or bwrap startup.
        startup=(root/"evidence/worker.stderr").read_bytes()
        assert CASE_TOKEN in startup and failure in startup,(root,startup[-2800:],xall[-2800:])
        # The invalid fixture failed during strict child initialization,
        # before either authorized read path can emit a response body.
        assert b"failed strict initialization" in x.stderr
        assert b"child stdout closed before a frame was received" in x.stderr
        assert b"Error: /conversation returned " not in xall and b"Error: /history returned " not in xall
        return dict(expected_refusal=failure.decode(),failure_stage="strict_component_initialization",
                    authorized_read_routes_reached=False,success_marker=False,libtest_exit_code=x.returncode)

    ok=actual(fresh("good"),pins["receipt"])
    neg={}
    neg["missing_carrier"]=actual(fresh("missing-carrier",db=False),pins["receipt"],failure=b"No such file or directory")
    neg["missing_receipt"]=actual(fresh("missing-receipt",receipt=False),pins["receipt"],failure=b"No such file or directory")
    neg["wrong_receipt_pin"]=actual(fresh("wrong-receipt-pin"),"0"*64,failure=b"independent receipt digest mismatch")
    corrupt=fresh("corrupt-carrier")
    corrupt_db=corrupt/"fixture/archive.sqlite"
    with closing(sqlite3.connect(corrupt_db.as_uri()+"?mode=rw",uri=True)) as c:
        body,=c.execute("SELECT payload FROM journal WHERE sequence=2").fetchone()
        assert c.execute("UPDATE journal SET payload=? WHERE sequence=2",(body+b" ",)).rowcount==1
        c.commit()
    verify=subprocess.run(COMMON+["--ro-bind","/","/","--clearenv","--",a.stage,
                                  "verify",corrupt_db,corrupt/"fixture/receipt.json"],
                          stdin=subprocess.DEVNULL,capture_output=True,timeout=8,check=False)
    assert verify.returncode==1 and not verify.stdout and b"SQLite stage content seal mismatch" in verify.stderr
    neg["corrupt_carrier"]=actual(corrupt,pins["receipt"],failure=b"non-zero exit status")
    neg["corrupt_carrier"]["independent_physical_fault"]="SQLite stage content seal mismatch"

    altered=fresh("different-valid-pin-wrong-seal",receipt=False)
    fake_receipt=altered/"fixture/receipt.json"
    changed=original|{"seal_sha256":"0"*64}
    save(fake_receipt,changed)
    verify=subprocess.run(COMMON+["--ro-bind","/","/","--clearenv","--",a.stage,"verify",
                                  altered/"fixture/archive.sqlite",fake_receipt],
                          stdin=subprocess.DEVNULL,capture_output=True,timeout=8,check=False)
    assert verify.returncode==1 and not verify.stdout and b"SQLite stage manifest mismatch" in verify.stderr
    neg["wrong_seal_with_anchored_receipt"]=actual(altered,digest(fake_receipt),failure=b"non-zero exit status")
    neg["wrong_seal_with_anchored_receipt"]["independent_physical_fault"]="SQLite stage manifest mismatch"
    assert all(digest(getattr(a,k))==h for k,h in pins.items())
    report=dict(schema="proteus-pr10i-cold-http-guard/v0",pins=pins,
                exact_http_router_positive_control=bool(ok),router_guard_statuses=ok,synthetic_only=True,
                no_listener_or_provider_or_tools=True,
                denied_archive_admission=neg,stages_receipts_and_workspaces_unchanged=True)
    save(work/"result.json",report)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
