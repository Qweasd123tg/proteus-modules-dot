"""Concurrent invocations on one real worker. All host replies are synthetic."""
from probe import *
import uuid
exe=sys.argv[1]
def uid(n):return str(uuid.UUID(int=n))
def overlap(profile,cause):
 p=subprocess.Popen([str(Path(exe).resolve())],cwd=CWD,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
 trace=[]
 def send(**fields):
  p.stdin.write((json.dumps({'jsonrpc':'2.0',**fields},ensure_ascii=False,separators=(',',':'))+'\n').encode())
 def read():
  assert select.select([p.stdout],[],[],4)[0],(profile,cause,'worker did not answer')
  line=p.stdout.readline()
  assert line,p.stderr.read()
  trace.append(line)
  return json.loads(line)
 call=dict(slot='context',module_id=profile)
 simple=profile=='simple'
 cfg=dict(memory_provider='notes') if simple else dict(providers=['notes'],max_context_bytes=900)
 def start(n):
  request=f'h:1:{n}'
  task=dict(cwd=f'/synthetic/{n}',text=f'isolated {n} 📌')
  attr=dict(execution_id=uid(100*n),agent=(None if n%2 else dict(session_id=uid(n),thread_id=uid(n+1),turn_id=uid(n+2))))
  send(id=request,method='build',params=dict(export=call,lineage=dict(root_invocation_id=request,parent_invocation_id=None,depth=0),params=dict(task=task,attribution=attr)))
  frame=read()
  assert frame['method']=='host.context.provide',frame
  assert frame['params']==dict(invocation_id=request,params=dict(provider_id='notes',task=task,metadata=dict(limit=5,text=task['text']) if simple else None)),frame
  assert frame['id']==f'm:1:{n}'
  return frame['id']
 def succeed(n):
  c=chunk('fixture',json.dumps({'id':n,'private':'📦'},ensure_ascii=False),path=f'{n}.md',metadata={'same':{'n':n}},render_mode='verbatim')
  send(id=f'm:1:{n}',result=[c])
 def completed(n):
  frame=read()
  assert frame['id']==f'h:1:{n}' and 'error' not in frame,frame
  chunks=frame['result']['result']['chunks']
  assert len(chunks)==(1 if profile=='codex_context' else 2)
  if len(chunks)>1:assert chunks[0]['content']==f'isolated {n} 📌'
  row=chunks[-1]
  assert row['path']==f'{n}.md' and row['metadata']['same']=={'n':n} and json.loads(row['content'])=={'id':n,'private':'📦'} and row['render_mode']=='verbatim',row
 try:
  send(id='h:1:0',method='initialize',params=dict(protocol_version='v3',component_id='context-pack',exports=[dict(**call,contract_version='v3',composition='select_one',module_config=cfg,host_features=[])]))
  assert read()['result']['exports'][0]['module_id']==profile
  # First callback remains outstanding through the second invocation.
  start(1);start(2)
  send(method='$/cancelRequest',params=dict(invocation_id='h:1:1',cause=cause))
  succeed(2);completed(2)
  succeed(1)
  assert read()=={'id':'h:1:1','jsonrpc':'2.0','error':{'code':-32800,'message':'canceled'}}
  # A late cancellation must not target the next invocation.
  send(method='$/cancelRequest',params=dict(invocation_id='h:1:1',cause=cause))
  start(3)
  send(id='m:1:3',error={'code':-32602,'message':'unknown context provider: notes'})
  frame=read()
  assert frame['id']=='h:1:3' and frame['error']=={'code':-32000,'message':'JSON-RPC error -32602: unknown context provider: notes'},frame
  start(4);succeed(4);completed(4)
 finally:
  p.stdin.close()
  try:p.wait(timeout=3)
  finally:
   if p.poll() is None:p.kill();p.wait(timeout=3)
  log=p.stderr.read()
  assert p.returncode==0 and not log,(p.returncode,log[:400])
 return trace
frames=[]
for p in ('simple','repo_aware','codex_context'):
 for cause in ('user','timeout','shutdown'):
  frames.extend(overlap(p,cause))
print('overlap=9 worker processes, 36 invocations, 36 provider callbacks; 18 OK, 9 explicit canceled, 9 expected provider errors; delayed A, successful B, late cancel A, unknown C, successful D')
print('frames',len(frames),'bytes',sum(map(len,frames)),'wire SHA256',hashlib.sha256(b''.join(frames)).hexdigest())

if len(sys.argv)>2:Path(sys.argv[2]+'-overlap.wire').write_bytes(b''.join(frames))
