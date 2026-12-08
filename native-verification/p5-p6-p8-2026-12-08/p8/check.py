"""Typed prompt preparation must not implicitly send a turn in a saved synthetic chat."""
from contextlib import contextmanager
from pathlib import Path
import argparse, hashlib, http.client, json, os, secrets, select, shutil, subprocess, time, tomllib, urllib.parse
import re
if not __debug__:
 raise SystemExit("Run without -O: acceptance gates require assertions")

def response_value(ans,rid,expected_error=None):
 assert ans.get("type")=="response" and ans.get("id")==rid, ans
 if expected_error is None:
  assert ans.get("ok") is True and ans.get("error") is None,ans
  return ans.get("output")
 assert ans.get("ok") is False and ans.get("error")==expected_error and ans.get("output") is None,ans
 return None

def inspect_preview(result):
 assert result=={"kind":"prompt","text":"Synthetic note: Зима 42"},result

def inspect_usage(value):
 assert isinstance(value,dict) and isinstance(value.get("requests"),list) and value["requests"],value
 assert any(row["status"]=="completed" for row in value["requests"]),value
 return value

def preview(call,present,label,baseline):
 assert call("history_summary",label+"-history-before")=={"messages":2}
 assert inspect_usage(call("usage_summary",label+"-usage-before"))==baseline
 output=call("execute_command",label,text="/note-view Зима 42",
             expected_error=None if present else "unknown command: /note-view")
 if present:inspect_preview(output)
 else:assert output is None
 assert inspect_usage(call("usage_summary",label+"-usage-after"))==baseline
 assert call("history_summary",label+"-history-after")=={"messages":2}
 return output

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for field in ("cli","receipt","core-source","reference","storage","scratch"):
  p.add_argument("--"+field,type=Path,required=True)
 p.add_argument("--pins-json",type=Path,help="Optional trusted build record with exact tree and cli/storage/reference SHA-256 for a different build; supply a matching CLI receipt as well.")
 opt=p.parse_args()
 root=opt.scratch.absolute()
 assert root.parent.is_dir() and not root.exists() and not root.is_symlink()
 assert all(shutil.disk_usage(x).free>2**31 for x in (root.parent,Path("/tmp")))
 TREE="a08def9163b5e82efbce95de0da8e745deb2f4c9"
 PINS={"cli":"3797593002b2919769045373ad1ad0c82f2cafab536f65fbfaaea9a7ac888358",
       "storage":"9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
       "reference":"2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c"}
 if opt.pins_json:
  record=json.loads(opt.pins_json.read_bytes())
  TREE=record["tree"]; PINS=record["pins"]
  assert re.fullmatch("[0-9a-f]{40}",TREE) and set(PINS)=={"cli","reference","storage"}
  assert all(re.fullmatch("[0-9a-f]{64}",v) for v in PINS.values())
 def sha(path):
  with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
 assert all(sha(getattr(opt,k))==v for k,v in PINS.items())
 receipt=json.loads(opt.receipt.read_bytes())
 assert receipt["tree"]==TREE and receipt["elf_sha256"]==PINS["cli"]
 cli=opt.cli.resolve(strict=True)
 assert subprocess.check_output(["git","-C",str(opt.core_source),"rev-parse",TREE+"^{tree}"],timeout=8).decode().strip()==TREE
 cfg=tomllib.loads(subprocess.check_output(["git","-C",str(opt.core_source),"show",
                TREE+":examples/configs/proteus.one-component.example.toml"],timeout=8).decode())
 cfg.pop("instructions",None)
 cfg["components"]["reference-agent"]["command"]=str(opt.reference.resolve(strict=True))
 cfg["components"]["session-storage"]["command"]=str(opt.storage.resolve(strict=True))
 cfg["tools"]["enabled"]=[]
 root.mkdir(mode=0o700,parents=False)
 @contextmanager
 def transport(kind,root,selector):
  config=root/'profile.json'
  if not config.exists():config.write_text(json.dumps(cfg))
  env={key:str(root) for key in ('HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME','XDG_STATE_HOME','TMPDIR')}
  env.update(PATH=os.defpath,LANG='C',TZ='UTC')
  base=[str(cli),'--config',str(config),'--cwd',str(root),*selector,'server',kind]
  token=secrets.token_hex(24)
  if kind=='http':base+=['--host','127.0.0.1','--port','0','--token',token,'--ready-stdout']
  with (root/(kind+'-stderr')).open('ab') as err, subprocess.Popen(base,env=env,cwd=root,
        stdin=subprocess.PIPE if kind=='stdio' else subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=err,bufsize=0) as proc:
   conn=None; pending=b''
   def line(timeout=15):
    nonlocal pending
    deadline=time.monotonic()+timeout
    while b'\n' not in pending:
     time_left=deadline-time.monotonic()
     assert time_left>0 and select.select([proc.stdout],[],[],time_left)[0], 'startup or response timeout'
     b=os.read(proc.stdout.fileno(),65536)
     assert b,('EOF',proc.poll(),(root/(kind+'-stderr')).read_bytes()[-3000:])
     pending+=b
     assert len(pending)<=16<<20
    s,pending=pending.split(b'\n',1)
    return json.loads(s)
   def request_http(method,path,value=None):
    conn.request(method,path,body=None if value is None else json.dumps(value),headers={'Content-Type':'application/json','Authorization':f'Bearer {token}'})
    response=conn.getresponse()
    buf=response.read(16<<20)
    assert response.status==200,(response.status,buf[:512])
    return json.loads(buf)
   addr=None
   try:
    if kind=='http':
     ready=line()
     origin=urllib.parse.urlsplit(ready['origin']);assert ready['type']=='http_ready' and origin.hostname=='127.0.0.1'
     conn=http.client.HTTPConnection(origin.hostname,origin.port,timeout=15)
     bootstrap=request_http('GET','/bootstrap')
     addr=bootstrap.get('session_dir')
     if addr is None:
      res=request_http('POST','/new-session',{'id':'fresh'})
      assert res['ok'],res
      addr=res['output']['session_dir']
     assert addr
    def call(name,rid,*,expected_error=None,**kv):
     value={'type':name,'id':rid,**kv}
     if kind=='http':
      suffix='' if name=='shutdown' else '?'+urllib.parse.urlencode({'session_dir':addr})
      ans=request_http('POST','/request'+suffix,value)
     else:
      proc.stdin.write((json.dumps(value)+'\n').encode())
      deadline=time.monotonic()+18
      while True:
       ans=line(max(.001,deadline-time.monotonic()))
       if ans.get('type')=='response' and ans.get('id')==rid:break
       assert time.monotonic()<deadline, ('missing response',rid)
     return response_value(ans,rid,expected_error)
    yield call, request_http, addr
    call('shutdown','stop')
    assert proc.wait(timeout=10)==0
   finally:
    if conn is not None:conn.close()
    if proc.poll() is None:
     proc.terminate()
     try:proc.wait(timeout=5)
     except subprocess.TimeoutExpired:proc.kill();proc.wait()

 NAME='note-view'
 PROMPT={'description':'Catalog witness for a saved note','prompt':'Synthetic note: $ARGUMENTS'}
 def check_free():
  assert all(shutil.disk_usage(x).free>2**31 for x in (root,Path('/tmp')))
 def per_profile(tag,present):
  check_free()
  sub=root/tag; sub.mkdir()
  target_cfg={**cfg}
  assert NAME not in target_cfg.get("commands",{})
  if present:target_cfg["commands"]={**target_cfg.get("commands",{}),NAME:PROMPT}
  (sub/"profile.json").write_text(json.dumps(target_cfg))
  with transport("http",sub,["--new-session"]) as (call,get,addr):
   path=Path(addr).resolve()
   assert path.is_relative_to(sub) and path!=sub
   seed=call("send","seed",text="Seed an ordinary synthetic note.")
   assert seed["text"].startswith("Fake final answer.")
   page_url="/history/page?"+urllib.parse.urlencode({"session_dir":str(path)})
   page=get("GET",page_url)
   assert page["total"]==2
   journal=path/"journal.jsonl"
   before=journal.read_bytes()
   assert before
   baseline=inspect_usage(call("usage_summary","seed-usage"))
   first=preview(call,present,"first-http",baseline)
   assert journal.read_bytes()==before and get("GET",page_url)==page
  assert journal.read_bytes()==before
  check_free()
  with transport("stdio",sub,["--resume-session",str(path)]) as (call,_,_):
   assert preview(call,present,"cold-stdio",baseline)==first
   assert journal.read_bytes()==before
  assert journal.read_bytes()==before
  check_free()
  with transport("http",sub,["--resume-session",str(path)]) as (call,get,addr):
   assert Path(addr).resolve()==path
   assert preview(call,present,"cold-http",baseline)==first
   assert get("GET",page_url)==page and journal.read_bytes()==before
  assert journal.read_bytes()==before and list(sub.rglob("journal.jsonl"))==[journal]
  check_free()
  return {"preview":first,"recorded_model_exchanges_before_and_after":len(baseline["requests"])}

 profiles={name:per_profile(name,present) for name,present in (("with-command",True),("without-command",False))}
 print(json.dumps({"source_tree":TREE,"binary_sha256":PINS,"profiles":profiles,
  "transports":["HTTP","cold stdio","cold HTTP"],"messages_per_fixture":2,
  "preview_writes_to_journal":False,"extra_recorded_model_exchanges":0,"tools_enabled":[],
  "no_external_model":True},indent=2,ensure_ascii=False))

if __name__=='__main__':
 main()
