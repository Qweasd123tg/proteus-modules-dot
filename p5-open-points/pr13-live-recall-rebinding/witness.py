"""Synthetic bounded observer: existing public workflow callbacks, no files/model."""
import json,re,time,uuid
from pathlib import Path
from component_runtime import PROTOCOL_VERSION,ProtocolError,run_component
def initialize(params):
 raw,=params['exports']
 assert (raw['slot'],raw['module_id'],raw['contract_version'],raw['composition'])==('workflow','state_fixture','v23','select_one')
 export={k:raw[k] for k in ('slot','module_id','contract_version','composition')}
 return {'protocol_version':PROTOCOL_VERSION,'component_id':params['component_id'],'exports':[export|{'module_features':[],'config_schema':None}]}
def invoke(peer,method,p):
 assert method=='run';task=p['task'];q=task['text']
 if re.fullmatch(r'store matrix[0-9a-f]{16} (?:A[12]|B1)',q):
  call={'id':str(uuid.uuid4()),'name':'remember_fact','surface':'function','raw_arguments':None,'args':{'kind':'fact','content':q[6:],'metadata':{'scope':'fixture'}}}
  result,=peer.host_call('host.tools.execute_batch',{'task':task,'calls':[call]})
  assert result['ok'] and result['output']=='Remembered (fact): '+q[6:],result
  observation={'write':True}
 elif re.fullmatch(r'matrix[0-9a-f]{16}',q):
  # Only the old fixture turn pauses; the callback is first invoked after the gate.
  base=Path(__file__).parent
  held=(base/'arm').exists() and not (base/'entered').exists()
  if held:
   (base/'entered').touch(exist_ok=False)
   until=time.monotonic()+20
   while not (base/'release').exists():
    assert time.monotonic()<until,'reader barrier timeout'
    time.sleep(.02)
   (base/'dispatch-after-release').touch(exist_ok=False)
  c=peer.host_call('host.context.build',{'task':task})
  observation=[{k:row[k] for k in ('content','source','metadata')} for row in c['chunks'] if row['source'].startswith('memory:')]
 else:raise ProtocolError('not a synthetic marker')
 text='WITNESS '+json.dumps(observation,sort_keys=True,separators=(',',':'));out={'text':text,'metadata':None}
 peer.host_call('host.events.emit',{'event':{'TurnFinished':{'output':out}}})
 msg={'id':str(uuid.uuid4()),'role':'Assistant','phase':None,'parts':[{'part_id':str(uuid.uuid4()),'provenance':'model','scope':'conversation','payload':{'Text':{'text':text}}}],'name':None,'tool_call_id':None,'metadata':None}
 return {'status':'success','result':{'output':out,'new_messages':[msg],'history_replacement':None,'compactions':[]}}
run_component(initialize,invoke)
