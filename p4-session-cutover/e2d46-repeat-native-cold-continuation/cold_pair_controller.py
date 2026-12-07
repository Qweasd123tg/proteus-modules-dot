#!/usr/bin/env python3
"""Nonshipping, one-fixture V2 -> V3 acceptance candidate. Never use a normal profile."""
import argparse
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import stat
import subprocess
import tempfile
import time
from urllib.parse import urlencode
import uuid

SMOKE = "45326c4cc388c66466866cb9c0924c655e18c9877641eee61f533a7f43f098ec"
SEALED = "cf2b21d56383845f6ac5d37590d6622e7bfb4a578237593501868c9f7a27402c"
OLD_CORE = "40f71426b2251e90c010cfdf45984df41f2ff228acfc0a6add615ae8ab9bc093"
OLD_STORAGE = "fe9a9fa1cf9c300f2f17a942820882c31a7c01031ae485cb3f0c23f9d191525d"
FIRST_TEXT = "first actual pair turn"
SECOND_TEXT = "second actual pair turn"
V2 = {"session_seq":1,"history_revision":3}
V3 = {"session_seq":2,"history_revision":4}
LIMIT = 1 << 20

def require(ok, why):
    if not ok:
        raise RuntimeError(why)

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def read_json(path, limit=LIMIT):
    with path.open("rb") as f:
        raw=f.read(limit+1)
    require(0<len(raw)<=limit,"JSON input is empty or oversized")
    return json.loads(raw)

def canonical_json(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode()

def pinned_module(path, digest, name):
    p=path.resolve(strict=True)
    require(sha(p)==digest,"runner dependency digest mismatch")
    spec=importlib.util.spec_from_file_location(name,p)
    require(spec is not None and spec.loader is not None,"invalid runner dependency")
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def under(root, raw):
    p=Path(raw)
    require(p.is_absolute() and p!=root and p.is_relative_to(root)
            and p.resolve(strict=True)==p,"not an exact physical fixture path")
    return p

def elf_receipt(path, binary, role, manifest_sha, tree):
    r=read_json(path)
    p=Path(r["path"])
    require(p.resolve(strict=True)==p and p.is_file() and p.name==binary
            and os.access(p,os.X_OK) and p.stat().st_size==r["bytes"],f"invalid {role} binary path")
    require(r["tree"]==tree and re.fullmatch(r"[0-9a-f]{40}",tree) and r["binary"]==binary
            and r["profile"]["test"] is False and "private-installed-pilot" in r["features"]
            and r["build_manifest_sha256"]==manifest_sha
            and sha(p)==r["sha256"],f"{role} is not the exact pinned nonshipping candidate")
    with p.open("rb") as f:
        require(f.read(4)==b"\x7fELF",f"{role} is not a Linux ELF")
    return p,r

def active_fixture_processes(root,stock):
    # Read process identity only, not argv, environment, or other process data.
    live=set()
    for proc in Path("/proc").iterdir():
        if not proc.name.isdecimal() or int(proc.name)==os.getpid():
            continue
        try:
            cwd=Path(os.readlink(proc/"cwd"))
            exe=Path(os.readlink(proc/"exe"))
        except (FileNotFoundError,PermissionError,ProcessLookupError):
            continue
        if exe==stock or (cwd.is_relative_to(root) and exe.name in ("proteus","proteus-session-storage-module")):
            live.add(int(proc.name))
    return live

def worker_descendants(parent,stock):
    # Process-host uses an independent process group for each worker, but
    # retains the isolated session created by this Core launch.
    found=set()
    for proc in Path("/proc").iterdir():
        if not proc.name.isdecimal():
            continue
        pid=int(proc.name)
        try:
            if pid!=parent and os.getsid(pid)==parent and (proc/"exe").samefile(stock):
                found.add(pid)
        except (FileNotFoundError,PermissionError,ProcessLookupError):
            pass
    return found

def physical_read(d,p,sdk,temp,stage,init,request,pin):
    # Independent process receives no history bytes, expected revision, or receipt.
    with tempfile.TemporaryDirectory(prefix=stage+"-",dir=temp) as area:
        scratch=Path(area)
        name=("service::handoff::audit::tests::e2d4_anchor::fresh_reader"
              "::read_scoped_text_in_fresh_process")
        env=dict(PATH="/usr/bin:/bin",HOME=area,TMPDIR=area,PROTEUS_TEST_E2D18_FRESH_READER="1",
                 PROTEUS_E2D38_PROFILE_PIN=pin,PROTEUS_TEST_E2D45_POST_EXIT_READER="1")
        payload=canonical_json([init,request])
        require(0<len(payload)<=64<<10,"oversized reader target")
        with subprocess.Popen([str(sdk),"--exact",name,"--ignored","--test-threads=1","--nocapture"],
                cwd=scratch,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,start_new_session=True) as child:
            try:
                out,err=child.communicate(payload,timeout=25)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid,signal.SIGKILL)
                child.communicate()
                raise
            rc,pid=child.returncode,child.pid
        d.reap_descendants()
        p.reaped(pid)
        require(rc==0 and out.count(b"1 passed; 0 failed")==1,f"{stage}: scoped physical reader failed")
        report,=map(json.loads,re.findall(rb"E2D45_POST_EXIT_V1=(\{[^\n]+\})",err))
        require(set(report)=={"pid","session_id","revision","rows"} and report["pid"]==pid
                and report["session_id"]==request["expected_session_id"],f"{stage}: wrong read identity")
        return report

def observe_native(f,d,p,stock,work,env,phase,revision,rows,sid,binding):
    # No stdin or caller-provided bytes: use only the embedded fixture scope.
    child_env=dict(env,PROTEUS_INTERNAL_RECORD_STORE="package-selected-sqlite-pilot-inspect-v1")
    with tempfile.TemporaryFile(dir=work) as stdout,tempfile.TemporaryFile(dir=work) as stderr:
        child=subprocess.Popen([str(stock)],cwd=work,env=child_env,stdin=subprocess.DEVNULL,
                               stdout=stdout,stderr=stderr,start_new_session=True)
        try:
            require(child.wait(timeout=15)==0,"native read-only pilot observer failed")
            line,=f.capture(stdout).splitlines()
            observation=json.loads(line)
        finally:
            f.reap_on_error(child)
    d.reap_descendants()
    p.reaped(child.pid)
    require(set(observation)=={"phase","head_sha256","seed"} and observation["phase"]==phase
            and re.fullmatch(r"[0-9a-f]{64}",observation["head_sha256"]),"worker did not distinguish the physical phase")
    seed=observation["seed"]
    require(seed["binding"]==binding and seed["terminal"]["current"]==revision
            and seed["state"]["usage"]["session_id"]==sid
            and seed["state"]["conversation"]["revision"]==revision
            and seed["state"]["conversation"]["messages"]==rows,
            "native phase observation differs from independent physical history")
    return observation

def request(port,method,route,token=None,body=None):
    connection=http.client.HTTPConnection("127.0.0.1",port,timeout=10)
    headers={"Content-Type":"application/json"}
    if token is not None:
        headers["Authorization"]="Bearer "+token
    try:
        connection.request(method,route,body=None if body is None else canonical_json(body),headers=headers)
        response=connection.getresponse()
        raw=response.read(LIMIT+1)
        require(len(raw)<=LIMIT,"oversized synthetic HTTP response")
        return response.status,json.loads(raw)
    finally:
        connection.close()

def turn_rows(prefix,rows,text):
    require(len(rows)==len(prefix)+2 and rows[:len(prefix)]==prefix,"history prefix changed or turn duplicated")
    user,assistant=rows[-2:]
    require(user["role"]=="User" and assistant["role"]=="Assistant","invalid appended turn roles")
    txt=lambda row: "".join(p.get("payload",{}).get("Text",{}).get("text","") for p in row["parts"])
    require(txt(user)==text and txt(assistant).startswith("Fake final answer."),"wrong saved turn content")

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--execute-nonshipping-synthetic-pair",action="store_true")
    for name in ("input","previous-result","core-receipt","modules-receipt","reader-receipt"):
        a.add_argument("--"+name,type=Path,required=True)
    a.add_argument("--core-tree",required=True)
    a.add_argument("--modules-tree",required=True)
    args=a.parse_args()
    if not args.execute_nonshipping_synthetic_pair:
        a.error("execution requires the explicit nonshipping synthetic fixture flag")
    os.umask(0o077)
    w=Path(__file__).resolve().parent.parent
    g=pinned_module(w/"pr11e2eg-public/sealed_genesis_controller.py", SEALED,"sealed")
    f=pinned_module(w/"pr11e2ea-public/product_smoke.py", SMOKE,"product_smoke")
    d=g.load_durable(w/"pr11e2dz-public/durable_controller.py")
    p=d.previous(w/"pr11e2du-public/controller.py")
    d.own_descendants()
    prior=read_json(args.previous_result)
    require(prior["core"]==OLD_CORE and prior["worker"]==OLD_STORAGE
            and prior["verified_first_persisted_history"]==[2,4] and prior["revision"]==V2
            and prior["stopped_isolated_pair_without_public_shutdown"] is True
            and prior["core_worker_binary_test_targets"] is False
            and prior["independently_read_after_exit"] is True and prior["installed_general"] is False,
            "previous pair did not leave a verified stopped V2 receiver")
    data=read_json(args.input)
    root=Path(data["root"])
    require(root.parent==Path("/tmp") and root.name.startswith("proteus-e2d44-pilot-")
            and root.resolve(strict=True)==root and root.is_dir(),"not the disposable nonshipping fixture")
    require(stat.S_IMODE(root.stat().st_mode)==0o700 and root.stat().st_uid==os.getuid(),"fixture not private")
    modmanifest=under(root,data["manifest"]); coremanifest=under(root,data["core_manifest"])
    require(sha(modmanifest)==data["sha256"] and sha(coremanifest)==data["core_manifest_sha256"],
            "compiled fixture manifest input changed")
    m=read_json(modmanifest); c=read_json(coremanifest)
    require(all(c[k]==m[k] for k in ("scratch","init","target")) and Path(c["scratch"])==root,
            "Core and writer address different physical fixtures")
    init,target=c["init"],c["target"]
    require(init["backend"]=="sqlite","this follow-up is only for the previously proved SQLite fixture")
    sid=target["expected_session_id"]
    require(str(uuid.UUID(sid))==sid and uuid.UUID(sid).int!=0,"invalid selected UUID")
    work=under(root,init["workspace"]); profile=under(root,init["profile"]["path"])
    saved=under(root,c["saved"]); stock=under(root,data["stock_executable"])
    require(saved==Path(data["saved"]) and stock==Path(c["stock_component"]["command"])
            and stock.parent==root/"bin" and stock.name=="proteus-session-storage-module",
            "invalid fixture publication paths")
    profile_json=read_json(profile)
    require(profile_json["modules"]["workflow"]=="coding.single_loop"
            and profile_json["components"][c["stock_id"]]==c["stock_component"]
            and sha(profile)==init["profile"]["file_sha256"],"profile changed or a substitute workflow was supplied")
    core,core_receipt=elf_receipt(args.core_receipt,"proteus","Core",data["core_manifest_sha256"],args.core_tree)
    modules,modules_receipt=elf_receipt(args.modules_receipt,"proteus-session-storage-module","Modules",
                                     data["sha256"],args.modules_tree)
    require(core_receipt["sha256"]!=OLD_CORE and modules_receipt["sha256"]!=OLD_STORAGE,
            "requires the new pair, not the original Genesis-only binaries")
    rr=read_json(args.reader_receipt)
    reader=f.pinned_elf(Path(rr["path"]),rr["sha256"])
    require(rr["exit"]==0 and reader.name=="fixture.elf","missing exact fixture-only read carrier")
    temp=under(root,str(root/"temp")); custody=under(root,str(temp/"custody"))
    require(under(root,m["custody"])==custody/d.SUBDIR,"Modules custody differs from fixture oracle")
    pub_path=under(root,data["published"])
    pub=p.record(pub_path.parent,pub_path.name)
    require(pub["init"]==init and pub["request"]==target,"publication identifies a different saved chat")
    baseline=p.record(custody,"baseline.json")
    require(baseline["init"]==init and baseline["target"]==target
            and Path(baseline["donor_journal"]).parent==saved,"baseline does not cover the selected donor")
    sibling=under(root,baseline["sibling_journal"]).parent
    require(sibling.parent==saved.parent and sibling!=saved,"sibling control is not a parallel chat")
    witness=g.witness(p,d,root,custody,pub["launch"])
    require(not active_fixture_processes(root,stock),"original native pair still attached")
    require(sha(stock)==OLD_STORAGE,"prior approved synthetic worker not intact; do not retry after a partial run")
    pin=init["profile"]["effective_sha256"]
    initial=pub["reply"]["seed"]["conversation"]["messages"]
    old=physical_read(d,p,reader,temp,"before-v2",init,target,pin)
    require(len(initial)==2 and old["revision"]==V2,"the already published receiver is not confirmed V2")
    turn_rows(initial,old["rows"],FIRST_TEXT)

    # Replace just the private pilot executable, never the profile or history.
    with tempfile.NamedTemporaryFile(prefix=".e2d46-worker-",dir=stock.parent,delete=False) as temp_exe:
        staged=Path(temp_exe.name)
    try:
        shutil.copy2(modules,staged)
        require(sha(staged)==modules_receipt["sha256"],"pilot copy differs from built worker")
        staged.replace(stock)
    finally:
        staged.unlink(missing_ok=True)
    env=dict(PATH="/usr/bin:/bin",LANG="C",HOME=str(root/"home"),TMPDIR=str(temp))
    binding=pub["launch"]["binding"]
    native_v2=observe_native(f,d,p,stock,work,env,"anchored",V2,old["rows"],sid,binding)
    token=secrets.token_hex(32)
    def cmd(chosen):
        return [str(core),"--config",str(profile),"--cwd",str(work),"--resume-session",str(saved),
                "--expect-session-id",chosen,"server","http","--host","127.0.0.1","--port","0",
                "--token",token,"--ready-stdout"]
    bad=f.probe("pilot wrong UUID",cmd(str(uuid.uuid4())),root,env)
    d.reap_descendants()
    require(bad["exit"]>0 and f.ready_port(bad["stdout"]) is None
            and "not the build-pinned synthetic pilot" in bad["stderr"],"wrong UUID reached native readiness")
    require(g.witness(p,d,root,custody,pub["launch"])==witness,"rejected launch altered donor or custody")
    require(not active_fixture_processes(root,stock),"wrong-target process still attached")
    q=urlencode({"session_dir":str(saved)})
    send=lambda path,text:dict(id="e2d46-second",text=text,session_dir=str(path))
    worker_pid=None
    with tempfile.TemporaryFile(dir=root) as stdout,tempfile.TemporaryFile(dir=root) as stderr:
        child=subprocess.Popen(cmd(sid),cwd=work,env=env,stdout=stdout,stderr=stderr,
                              stdin=subprocess.DEVNULL,start_new_session=True)
        try:
            end=time.monotonic()+15
            while (port:=f.ready_port(f.capture(stdout))) is None:
                if child.poll() is not None or time.monotonic()>=end:
                    detail=f.capture(stderr)[-1600:].replace(token,"<test http token>")
                    raise RuntimeError(f"candidate failed before protected HTTP readiness: {detail}")
                time.sleep(.025)
            (worker_pid,)=worker_descendants(child.pid,stock)
            require(request(port,"GET","/history?"+q,None)[0]==401
                    and request(port,"POST","/send","bad-token",send(saved,"unauthorized"))[0]==401,
                    "pilot socket did not enforce auth")
            status,before=request(port,"GET","/conversation?"+q,token)
            require(status==200 and before["source"]["session_id"]==sid
                    and before["conversation"]["messages"]==old["rows"],"HTTP V2 differed from cold read of all four rows")
            status,history=request(port,"GET","/history?"+q,token)
            require(status==200 and isinstance(history,list) and len(history)==4,"wrong protected V2 transcript width")
            status,denied=request(port,"POST","/send",token,send(sibling,"must-not-write"))
            require(status==200 and denied.get("ok") is False,"selected writer accepted neighboring chat")
            status,sent=request(port,"POST","/send",token,send(saved,SECOND_TEXT))
            require(status==200 and sent.get("ok") is True,
                    f"same-target second native turn failed: {sent.get('error','no error')!r}")
            status,after=request(port,"GET","/conversation?"+q,token)
            require(status==200 and after["source"]["session_id"]==sid,"second turn changed selected UUID")
            rows=after["conversation"]["messages"]
            turn_rows(old["rows"],rows,SECOND_TEXT)
            require(worker_descendants(child.pid,stock)=={worker_pid},"selected worker generation changed within turn")
        finally:
            # Selected route has no global /shutdown endpoint. Terminate only
            # the exact isolated synthetic process group that this run created.
            f.reap_on_error(child)
            d.reap_descendants()
            p.reaped(child.pid,*([] if worker_pid is None else [worker_pid]))
    require(not active_fixture_processes(root,stock),"new native pair not fully stopped")
    sealed=physical_read(d,p,reader,temp,"after-v3",init,target,pin)
    require(sealed["revision"]==V3 and sealed["rows"]==rows and len(rows)==6
            and len({old["pid"],child.pid,worker_pid,sealed["pid"]})==4,
            "post-exit physical V3 did not reproduce exactly the six protected HTTP rows")
    require(g.witness(p,d,root,custody,pub["launch"])==witness
            and sha(profile)==init["profile"]["file_sha256"] and sha(stock)==modules_receipt["sha256"],
            "fixture profile, receiver inode, original stock journal, or sibling moved")
    native_v3=observe_native(f,d,p,stock,work,env,"progress",V3,rows,sid,binding)
    require(native_v2["head_sha256"]!=native_v3["head_sha256"],"typed head did not change after second write")
    stale=f.probe("pilot genuine stale V2", [str(stock)], work,
        dict(env,PROTEUS_INTERNAL_RECORD_STORE="package-selected-sqlite-pilot-v1",
             PROTEUS_INTERNAL_PILOT_EXPECTED_HEAD_SHA256=native_v2["head_sha256"]))
    d.reap_descendants()
    require(stale["exit"]>0 and not stale["stdout"]
            and "selected pilot head changed after read-only matching" in stale["stderr"],
            "old authentic V2 digest did not fail before the SDK started")
    require(observe_native(f,d,p,stock,work,env,"progress",V3,rows,sid,binding)==native_v3
            and g.witness(p,d,root,custody,pub["launch"])==witness,"stale writer changed the committed V3")
    print("E2D46_LIVE_PILOT_PAIR="+json.dumps(dict(core=core_receipt["sha256"],worker=modules_receipt["sha256"],
        core_tree=core_receipt["tree"],modules_tree=modules_receipt["tree"],reader=rr["sha256"],history=[4,6],
        before=V2,after=V3,history_sha256=hashlib.sha256(canonical_json(rows)).hexdigest(),
        independently_read_exact_rows_after_pair_exit=True,durable_before_launch_rows_match_http=True,
        old_pair_absent=True, wrong_uuid_refused_before_ready=True,wrong_sibling_refused=True,
        protected_loopback=True,donor_and_sibling_unchanged=True,receiver_inode_unchanged=True,
        observed_phases=["anchored","progress"],real_previous_v2_pin_refused_before_sdk=True,
        core_worker_binary_test_targets=False,installed_general=False),sort_keys=True),flush=True)

if __name__=="__main__":
    main()
