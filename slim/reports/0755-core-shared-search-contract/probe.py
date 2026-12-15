"""Real rg and Component v1 stdio, with a scripted local tgrep child."""
import collections
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import sys
import tempfile

PROGRAM={"rg":"search-process/search.py","tgrep":"tgrep-search/tool.py"}
IDS={"rg":"python_rg","tgrep":"tgrep_search"}
FILES={
    "src/one.rs": [" beta  ", "  needle alpha  ", "  needle  два", "нет matches"],
    "src/two.txt": [" needle plain", "end"],
    "src/候補.rs": [" needle  提案 ", "other"],
    "src-old.rs": ["needle sibling "],
    "src:colon.rs": ["  needle\tcolon"],
    "other.md": ["    needle markdown    "],
}
def encoded(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode()+b"\n"

def path_prefix(prefix):
    return re.sub(r"^(?:\./)+","",prefix)

def normalization(root):
    paths=[root/"search-process/search.py",root/"tgrep-search/backend.py"]
    region=str(root)
    sys.path.insert(0,region)
    try:
        mods=[]
        for i,path in enumerate(paths):
            spec=importlib.util.spec_from_file_location(f"search_test_{i}",path)
            mod=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            mods.append(mod)
        pairs=[]
        for n,tail in itertools.product((0,1,2,3,8,64,1024),
                ("","/","x",".","..","./","././x","../x","候補","ß/","a././z"," ."," ＼./","路径","./候補/")):
            word="./"*n+tail
            one,two=(mod.normalize_prefix(word) for mod in mods)
            assert one==two==path_prefix(word)
            pairs.append((word,one))
        d=hashlib.sha256()
        for item in pairs:
            d.update(encoded(item))
        print("lexical prefixes",len(pairs),d.hexdigest())
    finally:
        sys.path.remove(region)

# Ordinary in-memory/search fixture. It exercises real subprocess result parsing
# and CLI plumbing but is not the native tgrep binary or its index.
MOCK = '''import json
import os
from pathlib import Path
import re
import sys

args=sys.argv[1:]
prefix=["--json","--engine","default","--max-filesize","1M","--index-path","mock index directory"]
assert args[:len(prefix)]==prefix,(args,prefix)
rest=args[len(prefix):]
indexed=True
if rest and rest[0]=="--no-index":
    indexed=False
    rest=rest[1:]
assert rest[0]=="--" and len(rest)==3 and rest[2]==".",rest
query=rest[1]
with Path(os.environ["FIXTURE_LOG"]).open("a",encoding="utf-8") as sink:
    sink.write(json.dumps([indexed,query],ensure_ascii=False)+"\\n")
rx=re.compile(query)
rows=json.loads(Path(os.environ["FIXTURE_ROWS"]).read_text())
print(json.dumps({"type":"begin"}))
for path,num,content in rows:
    if rx.search(content):
        print(json.dumps({"type":"match","data":{"path":{"text":"./"+path},
              "line_number":num,"lines":{"text":content+"\\n"}}},ensure_ascii=False))
'''

class Conn:
    def __init__(self, root, work, engine, trace, env, mock):
        self.process=subprocess.Popen([sys.executable,"-B",str(root/PROGRAM[engine])],
             cwd=work,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.trace, self.mid, self.seq=trace,IDS[engine],0
        exports=[self.selection("tool")]
        if engine=="rg":
            exports.append(self.selection("context_provider"))
        provided=[{**node,"contract_version":"v1","composition":"ordered_many",
                   "module_config":{"binary":str(mock),"index_path":"mock index directory"}
                                   if engine=="tgrep" else {},
                   "host_features":[]} for node in exports]
        manifest=self.initial(provided)
        assert manifest=={"protocol_version":"proteus.component/v1","component_id":"search-fixture",
                          "exports":[{**node,"contract_version":"v1","composition":"ordered_many",
                                      "module_features":[],"config_schema":None} for node in exports]}
    def selection(self,slot):
        return {"slot":slot,"module_id":self.mid}
    def roundtrip(self,obj):
        data=encoded(obj)
        self.trace.update(data)
        self.process.stdin.write(data)
        self.process.stdin.flush()
        usable,_,_=select.select([self.process.stdout],[],[],10)
        assert usable,(obj.get("method"),"worker timeout")
        raw=self.process.stdout.readline()
        assert raw.endswith(b"\n"),(self.mid,self.process.poll(),raw)
        self.trace.update(raw)
        reply=json.loads(raw)
        assert reply["jsonrpc"]=="2.0" and reply["id"]==obj["id"],(obj,reply)
        return reply["result"] if "result" in reply else {"error":reply["error"]}
    def initial(self,exports):
        return self.roundtrip({"jsonrpc":"2.0","id":"h:9:0","method":"initialize","params":{
            "protocol_version":"proteus.component/v1","component_id":"search-fixture","exports":exports}})
    def invoke(self,slot,method,body):
        self.seq+=1
        wire=f"h:9:{self.seq}"
        return self.roundtrip({"jsonrpc":"2.0","id":wire,"method":method,"params":{
           "export":self.selection(slot),"lineage":{"root_invocation_id":wire,
                    "parent_invocation_id":None,"depth":0},"params":body}})
    def finish(self):
        self.process.stdin.close()
        result=self.process.wait(timeout=10)
        assert result==0
        self.trace.update(b"exit=0\n")
        assert not self.process.stdout.read() and not self.process.stderr.read()
    def __enter__(self):
        return self
    def __exit__(self,*args):
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait(timeout=10)
        for f in (self.process.stdin,self.process.stdout,self.process.stderr):
            f.close()

def selection(path,prefixes,suffixes):
    return ((not prefixes or any(path.startswith(path_prefix(x)) for x in prefixes)) and
            (not suffixes or any(path.endswith(x) for x in suffixes)))

def matches(rows,args):
    if not args["query"].strip() or args["max_results"]==0:
        return []
    return [(path,n,line) for path,n,line in rows if re.search(args["query"],line)
            and selection(path,args["starts_with"],args["ends_with"])]

def check_chunks(chunks,engine,rows,args):
    predicted=matches(rows,args)
    limit=args["max_results"]
    actual=[(chunk["path"],chunk["metadata"]["line"],chunk["content"]) for chunk in chunks]
    if engine=="tgrep":
        assert actual==predicted[:limit],(engine,args,actual,predicted)
    else:
        assert len(actual)==min(limit,len(predicted)),(engine,args,actual,predicted)
        assert len(actual)==len(set(actual)) and all(row in predicted for row in actual)
    source="process:"+IDS[engine]
    for chunk,(path,n,text) in zip(chunks,actual,strict=True):
        meta={"line":n}
        if engine=="rg":
            meta["module_id"]="python_rg"
        assert chunk=={"source":source,"path":path,"content":text,
                       "render_mode":"source_annotated","score":None,"metadata":meta}
    return actual,len(predicted)

def check_reply(inner,engine,rows,args,id_):
    reply=inner["result"]
    chunks=reply["metadata"]["chunks"]
    actual,total=check_chunks(chunks,engine,rows,args)
    lines="\n".join("{}:{}: {}".format(path,n,line.strip()) for path,n,line in actual)
    meta={"results":len(actual),"chunks":chunks}
    if engine=="tgrep":
        meta.update(freshness=args["freshness"],
                    limit_reached=args["max_results"]>0 and total>=args["max_results"])
    assert reply=={"call_id":id_,"ok":True,"output":lines or "(no matches)","content":[],
                  "error":None,"metadata":meta},(engine,args,reply,meta)

def searchcases(engine):
    for query in ("needle","needle alpha","не существует","  ",""):
        for prefix,suffix,limit in [
            ([],[],40),(["src/"],[".rs"],1),(["././src/"],[".txt"],3),
            (["././src"],[".rs"],8),(["././src/候補","./src:colon"],[".rs"],4),
            (["./././"],[".md"],2),(["./src/unknown"],[],30),
            (["././"*128+"src/"],[".rs"],3),(["src/"],[".RS"],1),
            ([],[],0),
        ]:
            for freshness in (("indexed","current") if engine=="tgrep" else (None,)):
                args=dict(query=query,starts_with=prefix,ends_with=suffix,max_results=limit,use_case="fixture")
                if freshness is not None:
                    args["freshness"]=freshness
                yield args

def run(directory):
    root=directory/"examples/modules"
    normalization(root)
    with tempfile.TemporaryDirectory(prefix="core-search-fixture-") as tmp:
        base=Path(tmp)
        work=base/"work"
        work.mkdir()
        rows=[]
        for path,data in FILES.items():
            full=work/path
            full.parent.mkdir(parents=True,exist_ok=True)
            full.write_text("\n".join(data)+"\n",encoding="utf-8")
            rows.extend((path,n,line) for n,line in enumerate(data,1))
        (base/"events.json").write_bytes(encoded(rows))
        config=base/"rg.config"
        config.write_text("--threads=1\n")
        mock=base/"fixture-tgrep"
        mock.write_text(f"#!{sys.executable}\n"+MOCK)
        mock.chmod(0o700)
        fixture_log=base/"argv.jsonl"
        env={"HOME":str(base),"TMPDIR":str(base),"PATH":str(Path(shutil.which("rg")).parent)+":"+os.defpath,
             "LANG":"C.UTF-8","PYTHONHASHSEED":"0","FIXTURE_ROWS":str(base/"events.json"),
             "FIXTURE_LOG":str(fixture_log),"RIPGREP_CONFIG_PATH":str(config)}
        mode_log=[]
        counts=collections.Counter()
        for engine in PROGRAM:
            trace=hashlib.sha256()
            # Temporary fixture path is explicitly normalized in the setup record.
            class StableTrace:
                def update(self,data):
                    trace.update(data.replace(str(base).encode(),b"/offline-fixture"))
            with Conn(root,work,engine,StableTrace(),env,mock) as conn:
                found=conn.invoke("tool","list",None)["result"][0]["spec"]
                assert found["name"]=="search" and found["safety"]=="ReadOnly"
                for i,args in enumerate(searchcases(engine)):
                    id_=f"fixture-case-{i}-🌱"
                    req=dict(call=dict(id=id_,name="search",args=args,surface="function",raw_arguments=None),
                             cwd=".",attribution=dict(execution_id="offline",agent=None),skills={})
                    result=conn.invoke("tool","invoke",req)
                    check_reply(result,engine,rows,args,id_)
                    counts[engine+" ToolResult"]+=1
                    if engine=="rg":
                        query={**args,"text":args["query"],"cwd":"."}
                        del query["query"]
                        req=dict(input=dict(provider_id="python_rg",task=dict(cwd=".",text="fixture"),metadata=query),
                                 attribution=dict(execution_id="offline",agent=None),skills={})
                        provided=conn.invoke("context_provider","provide",req)
                        check_chunks(provided["result"],engine,rows,args)
                        counts["rg context provider"]+=1
                    elif args["query"].strip() and args["max_results"]:
                        mode_log.append([args["freshness"]=="indexed",args["query"]])
                conn.finish()
            print(engine,trace.hexdigest())
        assert [json.loads(line) for line in fixture_log.read_text().splitlines()]==mode_log
        print(sorted(counts.items()),"mock tgrep starts",len(mode_log))
        print("argv contract",hashlib.sha256(encoded(mode_log)).hexdigest())

if __name__=="__main__":
    run(Path(sys.argv[1]).resolve())
