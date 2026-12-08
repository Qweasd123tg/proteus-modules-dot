"""Real HTTP and stdio summaries on the same ongoing synthetic chat."""
from contextlib import contextmanager
from pathlib import Path
import argparse, hashlib, http.client, json, os, secrets, select, shutil, subprocess, time, tomllib, urllib.parse
p=argparse.ArgumentParser(description=__doc__)
for field in ("cli","receipt","core-source","reference","storage","scratch"):
 p.add_argument("--"+field,type=Path,required=True)
opt=p.parse_args()
root=opt.scratch.absolute()
assert root.parent.is_dir() and not root.exists() and not root.is_symlink()
assert all(shutil.disk_usage(x).free>2**31 for x in (root.parent,Path("/tmp")))
TREE="a08def9163b5e82efbce95de0da8e745deb2f4c9"
PINS={"cli":"3797593002b2919769045373ad1ad0c82f2cafab536f65fbfaaea9a7ac888358",
      "storage":"9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
      "reference":"2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c"}
def sha(path):
 with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
assert all(sha(getattr(opt,k))==v for k,v in PINS.items())
receipt=json.loads(opt.receipt.read_bytes())
assert receipt["tree"]==TREE and receipt["elf_sha256"]==PINS["cli"]
cli=opt.cli.resolve(strict=True)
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
   def call(name,rid,**kv):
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
    assert ans['id']==rid and ans['ok'],(name,ans)
    return ans.get('output')
   yield call, request_http, addr
   call('shutdown','stop')
   assert proc.wait(timeout=10)==0
  finally:
   if conn is not None:conn.close()
   if proc.poll() is None:
    proc.terminate()
    try:proc.wait(timeout=5)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()

def copied_history(get, path, n):
 suffix="?"+urllib.parse.urlencode({"session_dir":path})
 history=get("GET","/history"+suffix)
 page=get("GET","/history/page"+suffix)
 assert page["total"]==n and page["start"]==0 and page["messages"]==history and len(history)==n
 return history,page

with transport("http",root,["--new-session"]) as (call,get,addr):
 path=Path(addr).resolve()
 assert path.is_relative_to(root.resolve())
 for i in range(2):
  response=call("send",f"first-{i}",text=f"synthetic prompt {i}")
  assert response["text"].startswith("Fake final answer."),response
 warm_result=call("history_summary","summary-warm")
 assert warm_result=={"messages":4}
 warm,page=copied_history(get,addr,4)
 journal=path/"journal.jsonl"
 assert journal.is_file()
before=journal.read_bytes()
with transport("stdio",root,["--resume-session",str(path)]) as (call,_,_):
 assert call("history_summary","summary-stdio-cold")==warm_result
 assert journal.read_bytes()==before
 response=call("send","third",text="synthetic prompt 2")
 assert response["text"].startswith("Fake final answer."),response
 assert call("history_summary","summary-stdio-after-append")=={"messages":6}
written=journal.read_bytes()
assert written.startswith(before) and len(written)>len(before)
with transport("http",root,["--resume-session",str(path)]) as (call,get,addr):
 assert Path(addr).resolve()==path
 assert call("history_summary","summary-http-cold")=={"messages":6}
 final,newpage=copied_history(get,addr,6)
 assert final[:4]==warm and newpage["revision"]!=page["revision"]
 assert [row["text"] for row in final if row["role"]=="user"]==[
     "synthetic prompt 0","synthetic prompt 1","synthetic prompt 2"]
assert journal.read_bytes()==written
assert list(root.rglob("journal.jsonl"))==[journal]
print(json.dumps({"tree":TREE,"pins":PINS,"warm_http_messages":4,"cold_stdio_messages":4,
      "live_stdio_messages_after_append":6,"cold_http_history_page_and_summary_messages":6,
      "same_session_and_previous_prefix":True,"read_only_calls_leave_journal_bytes_unchanged":True,
      "model_requests_external":0},indent=2))
