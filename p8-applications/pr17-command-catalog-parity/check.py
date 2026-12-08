"""Catalog parity for a profile-defined prompt on the same saved synthetic chat."""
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

NAME='note-view'
PROMPT={'description':'Catalog witness for a saved note','prompt':'Synthetic note: $ARGUMENTS'}
EXPECTED={'name':NAME,'description':PROMPT['description'],'kind':'prompt','source':'profile','arguments':'[ARGUMENTS]'}
REQUIRED={'clear','help','history','mode','model','remember','status','usage'}
def check_free():
 assert all(shutil.disk_usage(x).free>2**31 for x in (root,Path('/tmp')))
def inspect(rows,with_entry):
 assert isinstance(rows,list)
 names=[r['name'] for r in rows]
 assert names==sorted(set(names))
 assert REQUIRED==set(names)-{NAME},names
 for r in rows:
  assert set(r)=={'name','description','kind','source','arguments'} and all(isinstance(v,str) for v in r.values())
  assert r['description'].strip()
  if r['name']==NAME: assert r==EXPECTED
  else: assert r['kind']=='service' and r['source']=='host'
 assert (NAME in names)==with_entry
 return rows
def per_profile(tag,present):
 check_free()
 sub=root/tag; sub.mkdir()
 target_cfg={**cfg}
 if present:target_cfg['commands']={NAME:PROMPT}
 (sub/'profile.json').write_text(json.dumps(target_cfg))
 with transport('http',sub,['--new-session']) as (call,get,addr):
  path=Path(addr).resolve()
  assert path.is_relative_to(sub) and path!=sub
  ok=call('send','seed',text='Synthetic catalog probe: saved ordinary message')
  assert ok['text'].startswith('Fake final answer.')
  page=get('GET','/history/page?'+urllib.parse.urlencode({'session_dir':addr}))
  assert page['total']==2
  journal=path/'journal.jsonl'
  before=journal.read_bytes()
  http=inspect(call('command_catalog','first-http'),present)
  assert journal.read_bytes()==before
 assert journal.read_bytes()==before
 check_free()
 with transport('stdio',sub,['--resume-session',str(path)]) as (call,_,_):
  assert call('history_summary','address-check')=={'messages':2}
  stdio=inspect(call('command_catalog','cold-stdio'),present)
  assert stdio==http and journal.read_bytes()==before
 assert journal.read_bytes()==before
 check_free()
 with transport('http',sub,['--resume-session',str(path)]) as (call,get,addr):
  assert Path(addr).resolve()==path
  repeated=inspect(call('command_catalog','cold-http'),present)
  newpage=get('GET','/history/page?'+urllib.parse.urlencode({'session_dir':addr}))
  assert newpage==page
  assert repeated==stdio and journal.read_bytes()==before
 assert journal.read_bytes()==before and list(sub.rglob('journal.jsonl'))==[journal]
 check_free()
 return http
yes=per_profile('with-entry',True)
no=per_profile('without-entry',False)
assert [r for r in yes if r['name']!=NAME]==no
def h(rows):return hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
print(json.dumps({'tree':TREE,'pins':PINS,'transports_per_profile':['http','stdio on same saved chat','http on same saved chat'],
                  'profile_row':EXPECTED,'control_without_profile_row':True,'service_rows_unchanged':len(no),
                  'catalog_rows_with_profile_command':len(yes),'sha256_canonical_json_with':h(yes),'sha256_canonical_json_without':h(no),
                  'messages_per_fixture':2,'profile_command_invocations':0,'journal_bytes_and_history_page_unchanged':True,
                  'enabled_tools':[],'external_model_requests':0},indent=2))
