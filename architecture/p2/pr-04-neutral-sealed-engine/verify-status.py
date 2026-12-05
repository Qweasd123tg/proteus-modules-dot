"""Four common host-only RecordStore RPC controls, all writes via sealed worker."""
import argparse, contextlib, hashlib, json, os, pathlib, stat, subprocess, tempfile, uuid
from contextlib import closing
H=lambda b:hashlib.sha256(b).hexdigest()
U=lambda n:str(uuid.UUID(int=(4<<76)|(2<<62)|n))
AB=(U(101),U(102))
def ok(v,expect):
 assert v.get('result')==expect, (v,expect)
def fail(v):
 assert 'error' in v and 'result' not in v,v
class RPC:
 def __init__(self,exe,fmt,root,mode,*,scope=11,log=12,inc=13):
  self.slot=dict(slot='record_store',module_id=fmt);self.idx=0
  self.p=subprocess.Popen([exe],cwd=root,stdin=-1,stdout=-1,stderr=subprocess.DEVNULL,env={'PATH':os.defpath,'PROTEUS_INTERNAL_RECORD_STORE':'1' if fmt=='sqlite' else 'jsonl-v1'})
  self.init=self.call('initialize',dict(protocol_version='v3',component_id='private-status-matrix',exports=[dict(self.slot,contract_version='v1',composition='select_one',host_features=[],module_config=dict(scope=U(scope),log_id=U(log),incarnation=U(inc),format=fmt+'-aggregate/v1',mode=mode))]))
 def call(self,m,b):
  rid='h:1:'+str(self.idx);self.idx+=1
  if m!='initialize':b=dict(export=self.slot,lineage=dict(root_invocation_id=rid,parent_invocation_id=None,depth=0),params=b)
  self.p.stdin.write((json.dumps(dict(jsonrpc='2.0',id=rid,method=m,params=b))+'\n').encode());self.p.stdin.flush()
  raw=self.p.stdout.readline()
  if not raw:return {'closed':True}
  r=json.loads(raw);assert r.get('id')==rid and 'method' not in r,r
  return r
 def read(self,op):return self.call('accepted',dict(operation_id=op))
 def append(self,r):return self.call('append_accepted',r)
 def close(self):
  self.p.stdin.close()
  try:self.p.wait(timeout=3)
  except subprocess.TimeoutExpired:self.p.kill();self.p.wait();raise
  finally:self.p.stdout.close()
def request(op,exp,n,seed=None):
 return dict(operation_id=op,expected_sequence=exp,accepted=dict(schema_version=1,contract='aggregate/v1',input_sha256=H(str(n if seed is None else seed).encode()),result=dict(count=1,sum=n,min=n,max=n)))
def acknowledgement(req,seq):
 return dict(operation_id=req['operation_id'],sequence=seq,accepted=req['accepted'])
def read_yes(r,ack):ok(r,dict(state='verified_accepted',receipt=ack))
def read_no(r):ok(r,dict(state='verified_absent'))
def tree(root,read_only):
 # Exclude SQLite ephemeral shared memory and an empty transient WAL, never nonempty WAL.
 out={}
 for p in sorted(root.rglob('*')):
  s=p.lstat();name=str(p.relative_to(root))
  if p.name.endswith('-shm') or (p.name.endswith('-wal') and not s.st_size):continue
  if stat.S_ISREG(s.st_mode):
   if not read_only and p.name.endswith('.write.lock'):continue # writer PID diagnostic may change
   out[name]=(p.read_bytes(),s.st_mode,s.st_nlink,s.st_ino,s.st_ctime_ns,s.st_mtime_ns)
  else:out[name]=(s.st_mode,s.st_ino) # WAL churn can affect containing directory mtime
 return out
def sidecars(root):return sorted(p.name for p in root.rglob('*') if p.name.endswith(('-shm','-wal')))
def run(exe,root,fmt):
 op_a,op_b=AB;a=request(op_a,0,7);a1=acknowledgement(a,1);b=request(op_b,1,-3);b2=acknowledgement(b,2)
 def client(mode='open_existing',expected=True,**kw):
  x=RPC(exe,fmt,root,mode,**kw)
  assert ('result' in x.init)==expected,x.init
  if not expected:assert 'closed' in x.init or 'error' in x.init,x.init
  return closing(x)
 # [1] Failed stale/future expected_revision from head=1 must not consume sequence.
 with client('create_new') as initial:ok(initial.append(a),a1)
 before=tree(root,True);cold_aux_before=sidecars(root)
 with client() as observer:
  cold_aux_in=sidecars(root)
  read_yes(observer.read(op_a),a1);read_no(observer.read(op_b))
  assert before==tree(root,True)
 cold_aux_after=sidecars(root)
 with client() as rejecting:
  before=tree(root,False)
  fail(rejecting.append(request(op_b,0,-3)))
  fail(rejecting.append(request(op_b,2,-3)))
  assert before==tree(root,False)
 with client() as observer:
  before=tree(root,True)
  read_no(observer.read(op_b));read_yes(observer.read(op_a),a1)
  assert before==tree(root,True)
  # Normal authorized write after the negative observations.
  ok(observer.append(b),b2)
 # [2] Cold bind then exact old retry when current head is newer. Variants stay conflicts.
 with client() as retries:
  before=tree(root,False)
  ok(retries.append(a),a1)
  fail(retries.append(request(op_a,0,8)))          # changed result, valid bounds
  fail(retries.append(request(op_a,0,7,999)))      # changed digest only, same result
  fail(retries.append(request(op_a,2,7)))          # expected_sequence only changed
  read_yes(retries.read(op_a),a1);read_yes(retries.read(op_b),b2)
  assert before==tree(root,False)
 # [3] Vary one binding identity at a time, same root; no mode can infer identity here.
 before=tree(root,True)
 for kw in (dict(scope=21),dict(log=22),dict(inc=23)):
  with client(expected=False,**kw) as rejected:pass
 assert before==tree(root,True)
 # [4] Independent read-only before and after a failed terminal at head=2.
 op_c=U(103);observations=[]
 fail_before=tree(root,False)
 for stage in ('before','after'):
  with client() as reader:
   before=tree(root,True)
   read_yes(reader.read(op_b),b2);read_no(reader.read(op_c))
   assert before==tree(root,True)
   observations.append(stage)
  if stage=='before':
   with client() as rejecting:
    fail(rejecting.append(request(op_c,1,5)))
 assert fail_before==tree(root,False)
 return dict(format=fmt,revision=dict(stale_rejected=1,future_rejected=1,next_seq=2),retry=dict(old_original_receipt=1,payload_digest_or_revision_variants_rejected=3),binding=dict(scope_log_incarnation_rejected=3),observation=dict(pure_status_stages=observations,prior_receipt_stable=True,new_operation_absent_after_reject=True,canonical_files_immutable_on_rejection=True,readonly_pid_and_file_metadata_unchanged=True,initial_status_aux_before_bind=cold_aux_before,initial_status_aux_during_binding=cold_aux_in,initial_status_aux_after_close=cold_aux_after))
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--worker',required=True);a.add_argument('--worker-sha',required=True);o=a.parse_args()
 worker=pathlib.Path(o.worker).resolve()
 with worker.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==o.worker_sha
 out=[]
 for fmt in ('jsonl','sqlite'):
  with tempfile.TemporaryDirectory(prefix='private-status-corpus-') as d:out.append(run(worker,pathlib.Path(d),fmt))
 print(json.dumps(dict(worker_sha256=o.worker_sha,results=out),indent=2))
