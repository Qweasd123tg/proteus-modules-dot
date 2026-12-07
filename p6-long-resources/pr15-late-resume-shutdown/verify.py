"""Authorized, local exact e670 lifecycle regression. All inputs are synthetic."""
import json, hashlib, http.client, os, select, secrets, shutil, signal, subprocess, tempfile, time
from pathlib import Path
from contextlib import closing, contextmanager, ExitStack
from urllib.parse import urlencode, urlsplit
from types import SimpleNamespace

W=Path(__file__).resolve().parents[2]
R=W/"recovery"
sha=lambda p: hashlib.file_digest(p.open("rb"),"sha256").hexdigest()
F=R/"p6-http-fence-native-witness.lLOGT9Ya/publication/verify.py"
assert sha(F)=="b5b1ecabfa18d16a584bf55b63f5e69a7cbe984a8aac2da48ae6487ca7527ddf"
B=R/"p6-http-fence-exact-native.78oFEWYB"
A=SimpleNamespace(original=R/"p6-owner-close.KDSACIXy",cli=B/"proteus",receipt=B/"native.json",
    reference=R/"pr11ah-reference/target/debug/proteus-reference-module",storage=R/"p8-sse-checked.111R85zT/proteus-session-storage-module-p5",
    core_source=R/"p5-headless-exact.0O9T3G/core",scratch=Path(__file__).resolve().parent,expect="candidate",
    sha="f9a77af47db05e20242a4152e14b7aaadf77ad4daec6625fc18fc3512bae3d49")

def call_http(port,token,path,body=None):
    with closing(http.client.HTTPConnection("127.0.0.1",port,timeout=2)) as c:
        c.request("POST" if body is not None else "GET",path,json.dumps(body) if body is not None else None,
                  {"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        v=c.getresponse(); raw=v.read(2**20); return v.status,json.loads(raw)
@contextmanager
def fresh(cli,wd):
    token=secrets.token_hex(24)
    env={k:str(wd) for k in ("HOME","TMPDIR","XDG_CONFIG_HOME","XDG_CACHE_HOME","XDG_STATE_HOME","XDG_DATA_HOME","PROTEUS_HOME")}
    env.update(PATH="/usr/bin:/bin",LANG="C")
    with subprocess.Popen([str(cli),"--config",str(wd.parent/"owner.json"),"--cwd",str(wd),"--new-session",
             "server","http","--host","127.0.0.1","--port","0","--token",token,"--ready-stdout"],
             env=env,cwd=wd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=True) as p:
        try:
            assert select.select([p.stdout],[],[],8)[0]
            j=json.loads(p.stdout.readline())
            u=urlsplit(j["origin"]); assert u.hostname=="127.0.0.1" and j["type"]=="http_ready"
            yield u.port,token,p
            s,res=call_http(u.port,token,"/shutdown",{})
            assert s==200 and res["ok"] and p.wait(timeout=4)==0
        finally:
            if p.poll() is None:
                os.killpg(p.pid,signal.SIGTERM);p.wait(timeout=4)

def run_case(files,fixture,root):
    with ExitStack() as s:
        wd,p,_,send,port,tok=s.enter_context(fixture["owner"](files,root/"app"))
        with fresh(files["cli"],wd) as (d,dt,dp):
            status,new=call_http(d,dt,"/new-session",{"id":"seed"}); assert status==200 and new["ok"],new
            target=Path(new["output"]["session_dir"]); assert target.is_relative_to(root)
            status,turn=call_http(d,dt,"/send",{"id":"write","session_dir":str(target),"text":"fixture list"})
            assert status==200 and turn["ok"] and json.loads(turn["output"]["text"])["agents"]==[],turn
        assert dp.poll()==0
        journal=target/"journal.jsonl"; assert journal.is_file()
        before=sha(journal); n=journal.stat().st_size; assert n>0
        query="?"+urlencode({"session_dir":str(target)})
        prev,history=call_http(port,tok,"/history"+query)
        assert prev==200 and "fixture list" in json.dumps(history)
        st,err=call_http(port,tok,"/config/local"+query);assert st>=400 and "session is not active" in str(err),(st,err)
        assert sha(journal)==before
        start=send("fixture start");assert start["status"]=="running"
        ids,polls=fixture["pid_probe"](s,wd,p,files["cli"])
        events=fixture["events"]
        starts=events(wd.parent/"owner.jsonl","SubagentStarted");assert len(starts)==1
        conn=s.enter_context(closing(http.client.HTTPConnection("127.0.0.1",port,timeout=5)))
        conn.request("POST","/shutdown","{}",{"Authorization":"Bearer "+tok,"Content-Type":"application/json"})
        deadline=time.monotonic()+4
        while not (wd/"cancel_blocked").is_file():
            assert time.monotonic()<deadline and p.poll() is None
            time.sleep(.005)
        try:
            st,late=call_http(port,tok,"/resume",{"id":"late","session_dir":str(target)})
            assert st==200 and late["ok"] is False and "shutting down" in late["error"],(st,late)
            st,notlive=call_http(port,tok,"/config/local"+query)
            assert st>=400 and "session is not active" in str(notlive),(st,notlive)
            st,during=call_http(port,tok,"/history"+query); assert st==200 and during==history
            assert sha(journal)==before and not (wd/"cooperative_cancel").exists()
        finally:
            (wd/"finish_cancel").touch()
        ack=conn.getresponse();assert ack.status==200 and json.loads(ack.read(2**20))["ok"]
        assert p.wait(timeout=5)==0 and all(f.poll(1400) for f in polls.values())
        ends=events(wd.parent/"owner.jsonl","SubagentFinished")
        assert len(ends)==1 and ends[0]["status"]=="cancelled" and (ends[0]["role"],ends[0]["child_thread_id"])==(starts[0]["role"],starts[0]["child_thread_id"])
        assert json.loads((wd/"cooperative_cancel").read_text())==ids and sha(journal)==before
        with fresh(files["cli"],wd) as (d,dt,last):
            st,opening=call_http(d,dt,"/resume",{"id":"positive","session_dir":str(target)})
            assert st==200 and opening["ok"] and opening["output"]["session_dir"]==str(target),(st,opening)
            st,live=call_http(d,dt,"/config/local"+query); assert st==200
            st,after=call_http(d,dt,"/history"+query);assert st==200 and after==history
        assert last.poll()==0
        return {"tree":"e670a2191d609b67217d59d967c0edbce3f9876c","binary_sha256":A.sha,
          "cold_donor_created_served_then_exited":True,"owner_cold_precondition":True,"late_resume_refused":True,
          "donor_not_registered_while_owner_closing":True,"donor_history_unchanged_during_shutdown":True,
          "donor_journal_byte_identical_through_owner_exit":True,"one_matching_cancelled_terminal":True,
          "owned_processes_exited":True,"new_owner_cold_resume_accepted_same_history":True}
if __name__=="__main__":
    prefix,tail=F.read_text().split("        with ExitStack() as stack:",1)
    env={"__name__":"pinchecked_fixture","run_case":run_case}
    exec(compile(prefix+"        return run_case(files,ns,root)\n","sha256_fixture","exec"),env)
    print(json.dumps(env["main"](A),indent=2))
