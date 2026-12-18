"""Measure exact native Markdown NDJSON frame bytes after warm source; no GPUI."""
import argparse
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
import time

FEATURE="surfaces.content.render_ack.v1"
BASE=["surfaces.content.v1","widgets.rich_text.v1","widgets.rich_text.inlines.v1",
      "widgets.content.v1","widgets.code_embedded.v1"]
CONTEXT={"languages":["mermaid","latex","md","markdown"],
         "theme":{"foreground":"#e6e6e6","background":"#161616"}}
VIEW="content:message-1"
SESSION="/fixture/session"

def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":")).encode()+b"\n"

class Render:
    def __init__(self,binary,mode):
        self.modern=mode=="ack"
        self.child=subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.write({"type":"hello","protocol":1,"workspace":"/fixture","features":BASE+([FEATURE] if self.modern else [])})
        if self.modern:
            reply,_=self.read()
            assert reply=={"type":"capabilities","features":[FEATURE]},reply
            self.write({"type":"enable_content_render_ack","nonce":"warm"})
            reply,_=self.read()
            assert reply=={"type":"content_render_ack_ready","nonce":"warm"},reply
        self.seq=0
        self.views=collections={}
    def write(self,value):
        data=encode(value)
        self.child.stdin.write(data)
        self.child.stdin.flush()
        return len(data)
    def read(self):
        line=self.child.stdout.readline()
        assert line, ("no response from worker",self.child.poll(),self.child.stderr.read())
        return json.loads(line),len(line)
    def close(self,view=VIEW,session=SESSION,scope="window"):
        self.write({"type":"close","context":scope,"session_dir":session,"view":view})
    def render(self, source, rev, view=VIEW, session=SESSION, scope="window", ctx=CONTEXT, language="text/markdown"):
        self.seq+=1
        request={"type":"render","context":scope,"view":view,"surface":"content","session_dir":session,
                  "content":{"language":language,"source":source,"context":ctx,"source_revision":rev}}
        if self.modern:
            request["render_request_id"]="req-"+str(self.seq)
        start=time.perf_counter_ns()
        sent=self.write(request)
        root,size=self.read()
        assert root["type"]=="view" and root["source_revision"]==rev and root["view"]==view and root["session_dir"]==session,root
        ack=0
        if self.modern:
            assert root["content_render"]=={"request_id":request["render_request_id"]},root.keys()
            done,ack=self.read()
            assert done=={"type":"render_done","view":view,"session_dir":session,
                          "render_request_id":request["render_request_id"],"outcome":"complete"},done
        return root["root"],(sent,size,ack,(time.perf_counter_ns()-start)/1000)
    def stop(self):
        self.child.stdin.close()
        assert self.child.wait(timeout=5)==0,self.child.stderr.read()

def document(kind,target):
    if kind=="prose":
        fragment="Paragraph with **bold**, *emphasis*, `inline code`, and [docs](https://example.com/manual?a=1&b=2).\n\n"
    else:
        fragment=("### Stage\n\nРезультат **готов**, см. [документ](https://example.com/manual?a=1&b=2).\n\n"
                  "| A | Б |\n|---|---|\n| 1 | 2 |\n\n```mermaid\ngraph TD; A-->B;\n```\n\n"
                  "```rust\nfn example() { println!(\"hi\"); }\n```\n\n")
    count=(target-20)//len(fragment.encode())
    return fragment*count+"Last streaming line: "

def run(binary,kind,size,mode,chunks, trial):
    h=Render(binary,mode)
    try:
        source=document(kind,size)
        initial,stat0=h.render(source,1)
        data=[]
        before_count=len(source.encode())
        for i in range(chunks):
            source+="abcde"*(32//chunks)
            after,stats=h.render(source,i+2)
            data.append(stats)
        assert len(source.encode())-before_count==160
        # Cold same-source parity is semantic tree parity, not incidental stable child IDs.
        h.close()
        cold,reset=h.render(source,1,session="/fixture/restarted",scope="other-window")
        def normal(x):
            if isinstance(x,list): return [normal(v) for v in x]
            if isinstance(x,dict): return {k:normal(v) for k,v in x.items() if k!="id"}
            return x
        assert normal(cold)==normal(after), (kind,mode,trial)
        # Replacement and repeated revision are not appends and still render.
        replacement="## Заново 🦀\n\n[docs][x]\n\n[x]: https://example.com/a"
        edited,replace=h.render(replacement,2,session="/fixture/restarted",scope="other-window")
        repeat,same=h.render(replacement,2,session="/fixture/restarted",scope="other-window")
        assert edited==repeat
        return {"initial_source":before_count,"tail_bytes":160,"updates":chunks,
             "warm_in":sum(v[0] for v in data),"warm_out_roots":sum(v[1] for v in data),
             "warm_out_done":sum(v[2] for v in data),
             "cold":stat0[:3],"last_append":data[-1][:3],
             "p50_rtt_us":round(median(v[3] for v in data),1),
             "replacement_and_reopen":True,"digest":hashlib.sha256(encode(normal(cold))).hexdigest()}
    finally:
        h.stop()

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("binary")
    parser.add_argument("--repeat",type=int,default=3)
    args=parser.parse_args()
    output=[]
    for kind,size in [("prose",22000),("mixed",22000),("mixed",66000)]:
        for mode in ("legacy","ack"):
            for frames in (1,32):
                runs=[run(str(Path(args.binary).resolve()),kind,size,mode,frames,i) for i in range(args.repeat)]
                item=runs[0]; item["p50_rtt_us"]=median(v["p50_rtt_us"] for v in runs)
                assert all((r["warm_in"],r["warm_out_roots"],r["warm_out_done"],r["digest"])==
                           (item["warm_in"],item["warm_out_roots"],item["warm_out_done"],item["digest"]) for r in runs)
                output.append({"kind":kind,"mode":mode,**item})
    print(json.dumps(output,ensure_ascii=False,indent=2))
