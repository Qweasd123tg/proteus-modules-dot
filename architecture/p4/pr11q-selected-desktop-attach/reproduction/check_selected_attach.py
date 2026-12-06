#!/usr/bin/env python3
"""Independent contract-checker controls; do not claim a real HTTP run."""
from copy import deepcopy

from selected_attach_probe import AttachReads, validate_reads, WORKSPACE

alias = WORKSPACE + "/admitted-text"
bootstrap = {"cwd": WORKSPACE, "session_dir": alias}
request_id = "pr11q-selected-attach-2"
idle = {"status":"idle", "running_run_ids":[], "running_runs":0,
        "pending_approvals":0,"pending_user_inputs":0}
resume = {"type":"response","ok":True,"id":request_id,"error":None,
          "output":{"workspace_path":WORKSPACE,"session_dir":alias,"activity":idle}}


def check(b, r):
    validate_reads(b,r,request_id=request_id,alias=alias)


def rejected(fn):
    try:
        fn()
    except (AssertionError, RuntimeError, ValueError):
        return True
    raise AssertionError("invalid observation accepted")


def main():
    check(bootstrap,resume)
    count=0
    for path,value in [
        (("session_dir",),None), (("cwd",),"/other")]:
        changed=deepcopy(bootstrap); changed[path[0]]=value
        rejected(lambda: check(changed,resume)); count+=1
    for path,value in [
        (("ok",),False),(("id",),None),(("output","session_dir"),"/different"),
        (("output","workspace_path"),"/other"),(("output","activity","status"),"running"),
        (("output","activity","running_runs"),False),(("output","activity","pending_approvals"),1),
        (("output","activity","running_run_ids"),["not-idle"])]:
        changed=deepcopy(resume); cursor=changed
        for key in path[:-1]:
            cursor=cursor[key]
        cursor[path[-1]]=value
        rejected(lambda: check(bootstrap,changed)); count+=1
    a=AttachReads(alias)
    rejected(a.receipt); count+=1
    print(f"validator controls: 1 accepted, {count} rejected; not an application test")

if __name__ == "__main__":
    main()
