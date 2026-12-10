from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
import hashlib
import json
import subprocess
import sys
import os
import select
import time

NAMES=[
    {"name":"work/тема"}, {"name":"main"}, {"name":"local/feature"},
]
MANY=[{"name":f"branch/{i:03d}"} for i in range(100)]
CASES = {
    "old-empty":{"current":None,"branches":[]},
    "false-empty":{"current":None,"branches":[],"truncated":False},
    "invalid-flag":{"current":"main","branches":NAMES,"truncated":"true"},
    "full-data":{"current":"main","branches":NAMES,"truncated":False},
    "old-detached":{"current":None,"branches":NAMES},
    "full-more-than-menu":{"current":"branch/002","branches":MANY,"truncated":False},
    "partial-data":{"current":"main","branches":NAMES,"truncated":True},
    "partial-empty":{"current":None,"branches":[],"truncated":True},
    "partial-detached":{"current":None,"branches":NAMES,"truncated":True},
    "partial-many":{"current":"branch/002","branches":MANY,"truncated":True},
}
data={
    "repository":True,"branch":"main","head":None,
    "upstream":None,"ahead":0,"behind":0,"truncated":False,"entries":[]
}
class Fixture(BaseHTTPRequestHandler):
    def log_message(self,*_): pass
    def do_GET(self):
        route=urlsplit(self.path).path
        self.server.calls.append(("GET",route))
        if route=="/workspace/branches": response=self.server.branches
        elif route=="/workspace/changes": response=data
        elif route=="/workspace/log": response={"head":"aabbccd"+"f"*33,"entries":[],"has_more":False}
        else:
            self.send_error(404)
            return
        body=json.dumps(response,ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_POST(self):
        self.server.calls.append(("POST",urlsplit(self.path).path))
        self.send_error(405)
def find(node,pred):
    if isinstance(node,dict):
        if pred(node):
            return node
        for v in node.values():
            hit=find(v,pred)
            if hit is not None:
                return hit
    elif isinstance(node,list):
        for v in node:
            hit=find(v,pred)
            if hit is not None:
                return hit
    return None
def wire(scenario,variant,origin,server):
    commands=[{"type":"hello","protocol":4,"features":[],"server":{"origin":origin,"token":"synthetic"}}]
    for view,surface in [("pop","popup"),("panel","panel"),("pop2","popup")]:
        commands.append({"type":"render","view":view,"context":"fixture","surface":surface,"session_dir":"/synthetic/session"})
    server.branches=CASES[scenario]
    server.calls=[]
    process=subprocess.Popen(["bin/"+variant+"-git-display"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    lines=[]
    pending=b""
    try:
        for cmd in commands:
            process.stdin.write((json.dumps(cmd)+"\n").encode())
            process.stdin.flush()
            view=cmd.get("view")
            if view is None:
                continue
            deadline=time.monotonic()+5
            while True:
                if b"\n" not in pending:
                    remaining=max(0.,deadline-time.monotonic())
                    ready=select.select([process.stdout],[],[],remaining)[0]
                    assert ready,(scenario,variant,view,"deadline",server.calls)
                    block=os.read(process.stdout.fileno(),65536)
                    assert block,(scenario,variant,view,process.poll())
                    pending+=block
                    continue
                line,pending=pending.split(b"\n",1)
                doc=json.loads(line)
                if doc.get("view")==view and doc.get("type")=="view":
                    lines.append(line+b"\n")
                    break
    finally:
        process.stdin.close()
        process.stdin=None
        try:
            _,stderr=process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            raise
        assert process.returncode==0 and not stderr,(scenario,variant,stderr)
    for _,route in server.calls: assert route in ("/workspace/branches","/workspace/changes","/workspace/log")
    assert all(method=="GET" for method,_ in server.calls)
    assert server.calls.count(("GET","/workspace/branches"))==1,(scenario,variant,server.calls)
    frames=list(map(json.loads,lines))
    assert [f["view"] for f in frames]==["pop","panel","pop2"],(scenario,variant,frames)
    assert all(f["type"]=="view" for f in frames)
    assert frames[0]["root"]==frames[2]["root"] # Cached snapshot and notice are shared.
    return b''.join(lines),frames,list(server.calls)
def selectors(frames):
    pop=frames[0]["root"]
    menu=find(frames[1]["root"],lambda n:n.get("type")=="menu" and n.get("hint")=="Переключить ветку")
    select=find(pop,lambda n:n.get("type")=="picker" and n.get("id")=="branches")
    assert menu is not None and select is not None, (pop, menu)
    return pop,menu,select
def check_delta(scenario,before,after):
    raw1,normal,log1=before
    raw2,changed,log2=after
    assert log1==log2,(scenario,log1,log2)
    _,menu,select=selectors(changed)
    branches=CASES[scenario]["branches"]
    assert len(select["options"])==len(branches)
    assert len([x for x in menu["items"] if x.get("action")=="checkout"])==min(len(branches),60)
    assert len([x for x in menu["items"] if x.get("action")=="create_branch"])==1
    assert len([x for x in menu["items"] if x.get("selected")])==int(CASES[scenario].get("current") is not None)
    assert select["action"]=="checkout"
    if CASES[scenario].get("truncated") is not True:
        assert raw1==raw2,scenario
        return
    pop1,menu1,select1=selectors(normal)
    pop2,menu2,select2=selectors(changed)
    assert pop2["children"][1]["text"]=="Список веток неполный."
    assert menu2["items"][1]["label"]=="Список веток неполный." and menu2["items"][1]["disabled"]
    assert select2["empty"]=="Нет совпадений в загруженной части"
    select2["empty"]=select1["empty"]
    if not branches:
        assert pop1["children"][1]["text"]=="Веток нет."
        assert menu1["items"][1]["label"]=="Веток нет"
        pop2["children"][1]["text"]=pop1["children"][1]["text"]
        menu2["items"][1]["label"]=menu1["items"][1]["label"]
    else:
        del pop2["children"][1]
        del menu2["items"][1]
    changed[2]["root"]=changed[0]["root"]
    assert changed==normal,(scenario,log1)
with ThreadingHTTPServer(("127.0.0.1",0),Fixture) as server:
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        chosen=sys.argv[1:] or ["before","after","stack-before","stack-after"]
        results={}
        for v in chosen:
            digest=hashlib.sha256()
            for scenario in CASES:
                outcome=wire(scenario,v,f"http://127.0.0.1:{server.server_address[1]}",server)
                results[v,scenario]=outcome
                digest.update(outcome[0])
                Path(v,f"native-{scenario}.ndjson").write_bytes(outcome[0])
            print(v,len(CASES),digest.hexdigest())
        if len(chosen)>1:
            for a,b in zip(chosen[::2],chosen[1::2]):
                for scenario in CASES:
                    check_delta(scenario,results[a,scenario],results[b,scenario])
    finally:
        server.shutdown()
        thread.join()
