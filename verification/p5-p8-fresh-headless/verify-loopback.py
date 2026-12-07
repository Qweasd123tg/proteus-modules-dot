#!/usr/bin/env python3
import hashlib,json,os,pathlib,secrets,select,signal,subprocess,tempfile,tomllib,urllib.parse,urllib.request
import argparse
p=argparse.ArgumentParser(description="Run the pinned cold-restore loopback check in isolated temporary roots.")
for field in ("core-source","cli","reference","upstream-worker","p5-worker","scratch"):
    p.add_argument("--"+field,type=pathlib.Path,required=True)
args=p.parse_args()
c,cli,ref,stock,patched,scratch=[v.resolve(strict=True) for v in
    (args.core_source,args.cli,args.reference,args.upstream_worker,args.p5_worker,args.scratch)]
expected_cli_sha="a0b6d043327a1216abdea22f54dd743d9b669c2d024d2b44a1778c3e789a295f"
workers={
    "upstream": (stock, "cd13bed8bcaf8cbdec33db9e7eff2f759e06009e539b926bb84129c329e4da10"),
    "with_p5": (patched, "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06"),
}
def digest(f):
 with f.open('rb') as x:return hashlib.file_digest(x,'sha256').hexdigest()
assert digest(cli)==expected_cli_sha
assert digest(ref)=='2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c'
profile=c/'examples/configs/proteus.one-component.example.toml'
text='Synthetic served history after cold reopen'
http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
out={}
for name,(worker,sha) in workers.items():
 assert digest(worker)==sha
 with tempfile.TemporaryDirectory(prefix='tcp-check.',dir=scratch) as h:
  x=pathlib.Path(h); env=dict(PATH='/usr/bin:/bin',LANG='C',**{k:h for k in ['HOME','TMPDIR','XDG_CONFIG_HOME','XDG_CACHE_HOME','XDG_STATE_HOME','XDG_DATA_HOME','PROTEUS_HOME']})
  cfg=tomllib.loads(profile.read_text());cfg.pop('instructions',None)
  cfg['components']['session-storage']['command']=str(worker)
  cfg['components']['reference-agent']['command']=str(ref)
  cp=x/'fixture.json';cp.write_text(json.dumps(cfg)); args=[str(cli),'--config',str(cp),'--cwd',h,'--new-session']
  q=subprocess.run(args+[text],cwd=x,env=env,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=15,check=True)
  answer,=[line for line in q.stdout.splitlines() if line.startswith('Fake final answer.')]
  journal,=x.rglob('journal.jsonl');good=journal.read_bytes()
  header=journal.parent/('.storage-cache-'+hashlib.sha256(b'display-view-v1-head').hexdigest()+'.json')
  if header.exists(): header.rename(x/'withheld-derived-history-only')
  token=secrets.token_hex(24)
  with tempfile.TemporaryFile(mode='w+',dir=x) as err,subprocess.Popen(args+['server','http','--host','127.0.0.1','--port','0','--token',token,'--ready-stdout'],env=env,cwd=x,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=err,text=True,start_new_session=True) as p:
   try:
    assert select.select([p.stdout],[],[],10)[0]
    ready=json.loads(p.stdout.readline()); endpoint=urllib.parse.urlsplit(ready['origin'])
    assert ready['type']=='http_ready' and endpoint.hostname=='127.0.0.1' and endpoint.scheme=='http'
    def call(path,body=None):
     req=urllib.request.Request(ready['origin']+path,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'},data=None if body is None else json.dumps(body).encode())
     return http.open(req,timeout=8)
    with call('/resume/stream',{'id':'synthetic','session_dir':str(journal.parent)}) as q:
     frames=[json.loads(f) for f in q.read(400000).splitlines() if f.strip()]
    assert len(frames)==1 and frames[0]['type']=='finished',frames
    resp=frames[0]['response']; assert resp['ok'] and resp['id']=='synthetic'
    assert resp['output']['session_dir']==str(journal.parent)
    address='?'+urllib.parse.urlencode({'session_dir':str(journal.parent)})
    def collect():
     with call('/events'+address) as s:
      assert s.headers.get_content_type()=='text/event-stream'
      for _ in range(24):
       line=s.readline(100000)
       assert line
       if not line.startswith(b'data: '):continue
       payload=json.loads(line[6:])
       if payload.get('type')!='event' or payload['event'].get('type')!='session_snapshot':continue
       view=payload['event']['snapshot']
       if view.get('history') is not None:return view
     raise RuntimeError('verified SSE snapshot not seen')
    a,b=collect(),collect()
    assert a['session_id']==b['session_id'] and a['history']==b['history'] and a['history']['before']==0
    rows=[(v['role'],v['text']) for v in a['transcript']]
    assert rows==[('user',text),('assistant',answer)],rows
    assert b['transcript']==a['transcript'] and journal.read_bytes()==good
    with call('/shutdown',{}):pass
    assert p.wait(timeout=8)==0
   finally:
    if p.poll() is None:
     os.killpg(p.pid,signal.SIGTERM)
     try:p.wait(timeout=4)
     except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
  out[name]=dict(only_finished=True,roles=[r for r,_ in rows],cursor_same_after_reconnect=True,journal_identical=True,worker_sha256=sha)
print(json.dumps(out,indent=2))
