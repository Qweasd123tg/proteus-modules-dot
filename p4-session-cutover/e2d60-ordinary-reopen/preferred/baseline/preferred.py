"""Baseline only: track a synthetic preferred saved target and its positively identified neighbor."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import time
from urllib.parse import urlencode

w = Path(__file__).resolve().parent.parent
p = w/"pr11e2e60-native/ordinary-reopen.py"
assert hashlib.sha256(p.read_bytes()).hexdigest() == "51adce37b6737cbda4599ccac6a5df40670833b5579fa7b747094886e6a64e9b"
spec=importlib.util.spec_from_file_location("cold",p)
n=importlib.util.module_from_spec(spec); spec.loader.exec_module(n)
u=n.up; s=n.s; d=n.d; h=n.h; require=n.require; sha=n.sha

def preferred(group, rel, sib, journal):
    work,cfg,env,slot,sid=group
    other,other_id=sib
    env=dict(env,PATH=f"{rel}/bin:/usr/bin:/bin",PROTEUS_HTTP_PREFERRED_SESSION=str(slot))
    require([k for k in env if k.startswith("PROTEUS_")]==["PROTEUS_HTTP_PREFERRED_SESSION"],
            "unexpected startup selector")
    before={p:sha(p) for q,j in [(slot,journal),(other,other/journal.name)]
            for p in n.target_files(q,j)}
    token=secrets.token_hex(32)
    cmd=[rel/"proteus","--config",cfg,"--cwd",work,"server","http","--host","127.0.0.1",
         "--port","0","--token",token,"--ready-stdout"]
    with tempfile.TemporaryFile(dir=work) as out,tempfile.TemporaryFile(dir=work) as err:
        proc=subprocess.Popen(cmd,env=env,cwd=work,stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True)
        try:
            end=time.monotonic()+12
            while (port:=s["ready_port"](s["capture"](out))) is None:
                if proc.poll() is not None or time.monotonic()>end:
                    raise RuntimeError("preferred startup did not become ready: "+s["capture"](err).replace(token,"<token>")[-600:])
                time.sleep(.03)
            boot=s["request"](port,token,"/bootstrap")
            require(boot["cwd"]==str(work) and boot["session_dir"]==str(other),"not the same workspace ordinary sibling")
            item=s["request"](port,token,"/conversation?"+urlencode({"session_dir":boot["session_dir"]}))
            rows=item["conversation"]["messages"]
            require(item["source"]["session_id"]==other_id and other_id!=sid and len(rows)==2 and "-sibling-seed" in json.dumps(rows),"wrong identity")
            stderr=s["capture"](err)
            require("warning: could not restore preferred HTTP session" in stderr
                    and "legacy session ownership was transferred to Conversation" in stderr,"fallback reason not established")
            require(s["request"](port,token,"/shutdown",{"id":"preferred-baseline"})["ok"]
                    and proc.wait(timeout=5)==0,"shutdown failed")
        finally:
            s["reap_on_error"](proc);d.reap_descendants()
    after={p:sha(p) for p in before}
    changes=[str(p.name) for p in before if before[p]!=after[p]]
    require(before[journal]==after[journal] and before[slot/"session.json"]==after[slot/"session.json"]
            and before[n.target_files(slot,journal)[2]]==after[n.target_files(slot,journal)[2]],"requested donor changed")
    return {"method":"ordinary HTTP preferred env","requested":"migrated","bootstrap":"ordinary sibling",
            "sibling_verified_by_uuid_and_content":True,"transferred_warning_stderr":True,
            "turn_sent":False,"requested_stock_files_changed":False,"changed_file_count_both":len(changes)}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--disposable-preferred",action="store_true")
    require(ap.parse_args().disposable_preferred,"requires synthetic scope")
    refer=h.pinned(w,*h.REFERENCE)
    root=Path("/tmp")/("proteus-e2d56-"+secrets.token_hex(8));root.mkdir(mode=0o700)
    old=os.umask(0o077)
    try:
        rt=root/"runtime";(rt/"state/session-cutover-v1").mkdir(parents=True,mode=0o700)
        rel=u.release(rt,"20261207T044000Z-2",u.B)
        result={}
        for kind in ("jsonl","sqlite"):
            group,(journal,donor),rows=u.seed(root,rel,kind,refer)
            sib=n.sibling_make(group,rel,kind)
            result[kind]=preferred(group,rel,sib,journal)
            require(u.stock_probe(group,rows,rel,"e2d56-fixture admitted anchored")==rows and sha(journal)==donor,"selected mismatch")
        print(json.dumps(result,sort_keys=True))
    finally:
        os.umask(old);shutil.rmtree(root)
if __name__=="__main__":main()
