#!/usr/bin/env python3
"""Public v2 session_storage RPC; ordinary v21 reader across supported writer/slot changes."""
import argparse,contextlib,hashlib,json,os,pathlib,select,subprocess,tempfile,uuid
from contextlib import ExitStack
def uid(): return str(uuid.uuid4())
def fp(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def canonical(v): return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def h(v): return hashlib.sha256(canonical(v)).hexdigest()
class Worker:
 def __init__(self,worker,backend,cwd):
  self.p=subprocess.Popen([worker],cwd=cwd,env={'LANG':'C','LC_ALL':'C','PATH':'/usr/bin:/bin','TZ':'UTC'},stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  self.backend=backend; self.n=-1
  r=self.rpc('initialize',dict(protocol_version='v3',component_id='legacy-fixture',exports=[dict(slot='session_storage',module_id=backend,contract_version='v2',composition='select_one',module_config={},host_features=[])]))
  assert 'result' in r,r
 def close(self):
  self.p.stdin.close()
  try: self.p.wait(2)
  except subprocess.TimeoutExpired: self.p.kill(); self.p.wait(3)
 def rpc(self,method,params):
  self.n+=1; i='h:1:'+str(self.n)
  msg=dict(jsonrpc='2.0',id=i,method=method,params=params)
  self.p.stdin.write(canonical(msg)+b'\n'); self.p.stdin.flush()
  assert select.select([self.p.stdout],[],[],8)[0], 'worker timed out'
  raw=self.p.stdout.readline()
  if not raw: raise AssertionError('worker exit '+str(self.p.poll()))
  v=json.loads(raw); assert v['id']==i,v
  return v
 def request(self,op,mayerr=False,**params):
  i='h:1:'+str(self.n+1)
  v=self.rpc('execute',{'export':{'slot':'session_storage','module_id':self.backend},'lineage':{'root_invocation_id':i,'parent_invocation_id':None,'depth':0},'params':dict(operation=op,**params)})
  if 'error' in v:
   if mayerr:return {'explicit_error':v['error']}
   raise AssertionError(str((op,v['error']))[:480])
  return v['result']
def msg(s):return dict(id=uid(),role='User',parts=[dict(part_id=uid(),scope='conversation',provenance='user',payload={'Text':{'text':s}})],metadata=None,name=None,phase=None,tool_call_id=None)
def append(w,l,revision,s,t):
 n=revision['history_revision']; operation_id=uid(); m=msg(s)
 c=dict(lease=l,operation_id=operation_id,expected=revision,timestamp_ms=1,attribution=dict(execution_id=None,thread_id=t,turn_id=None),entry=dict(kind='history_mutated',payload=dict(previous_revision=n,new_revision=n+1,mutation='append',messages=[m],compaction=None,tool_results=[])))
 ack=w.request('commit',commit=c)['ack'];return ack['revision'],ack['record']
def run(worker,b):
 with tempfile.TemporaryDirectory(prefix='proteus-synthetic-legacy-'+b+'-',dir='/tmp') as td, ExitStack() as e:
  d=pathlib.Path(td);workspace=d/'workspace';workspace.mkdir();root=d/'config';root.mkdir()
  w=Worker(worker,b,d);e.callback(w.close);r=Worker(worker,b,d);e.callback(r.close);assert w.p.pid!=r.p.pid
  session=uid();thread=uid(); create=dict(config_root=str(root),workspace_path=str(workspace),session_id=session,parent_session_id=None)
  d0=w.request('create',**create)['descriptor']; loc=d0['session']; a=w.request('acquire_writer',session=loc); l0=a['lease'];rev=a['revision']
  old=[]
  for s in ('old-one','old-two','old-three'):
   rev,rec=append(w,l0,rev,s,thread);old.append(rec)
  oldpin=r.request('open_snapshot',session=loc)['snapshot']
  def page(sn,after):return r.request('read_records',mayerr=True,snapshot=sn,after_seq=after,limit=1)
  p=page(oldpin,0)['page'];assert p['records']==old[:1] and p['next_after_seq']==1,p
  w.request('release_writer',lease=l0);a=w.request('acquire_writer',session=loc);l=a['lease'];rev=a['revision']
  assert rev['session_seq']==3
  p=page(oldpin,1)['page'];assert p['records']==old[1:2] and p['next_after_seq']==2,p
  w.request('delete',lease=l,operation_id=uid())
  d1=w.request('create',**create)['descriptor'];newloc=d1['session'];a=w.request('acquire_writer',session=newloc);rev=a['revision'];lease=a['lease']
  assert d1['local_path']==d0['local_path'] and d1['session']['session_id']==session and d1['session']!=loc and lease['generation']!=l['generation'] and rev['session_seq']==0
  new=[]
  for s in ('new-one','new-two','new-three'):
   rev,rec=append(w,lease,rev,s,thread);new.append(rec)
  newsp=r.request('open_snapshot',session=newloc)['snapshot']
  assert oldpin['revision']==newsp['revision'] and oldpin['content_sha256']!=newsp['content_sha256']
  # Continue the SAME handle and exact old cursor. Require the exact preserved old prefix in this sealed baseline.
  x=page(oldpin,2)
  assert 'explicit_error' not in x, x
  assert x['page']['snapshot']==oldpin and x['page']['records']==old[2:] and x['page']['next_after_seq'] is None,x
  disposition='old_prefix_preserved'; detail=None
  assert page(newsp,2)['page']['records']==new[2:]
  # Fresh writer reopens the same slot exclusively through official public API; never write through a historical reader.
  w.request('release_writer',lease=lease)
  return dict(backend=b,ordinary_workers=2,session_ids_equal=True,slot_paths_equal=True,writer_generation_changed=True,reader_retained_before_recreation=True,old_and_new_revision=oldpin['revision'],first_two_pages_before_recreation='exact',third_page_after_recreation=disposition,error_message=detail,new_third_page_matches=True,old_row_hash=h(old[-1]),new_row_hash=h(new[-1]))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('worker');args=p.parse_args()
 assert fp(args.worker)=='1849e174791bc932a7867648ef2af4c8be0972a146b5ecb981a61143d0f6bd90'
 print(json.dumps(dict(worker_sha256=fp(args.worker),isolated_worker_environment_sha256=h({'LANG':'C','LC_ALL':'C','PATH':'/usr/bin:/bin','TZ':'UTC'}),cases=[run(args.worker,b) for b in ('jsonl','sqlite')]),ensure_ascii=False,indent=2))
