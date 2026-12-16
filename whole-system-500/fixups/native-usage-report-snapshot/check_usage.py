import sys, importlib, json, itertools
from pathlib import Path
from unittest.mock import patch
def load(prefix):
    sys.path.insert(0,str(Path(prefix)/'examples/performance/coding-harness'))
    long = importlib.import_module('long_report')
    usage = importlib.import_module('usage_report')
    report = importlib.import_module('report')
    sys.path.pop(0)
    for name in ('long_report','usage_report','report','pi_terminal'): sys.modules.pop(name)
    return long,usage,report
old,new=map(load,['before','after'])
def shot(stack, artifacts, *, pipeline=False, timeout=False, settled=True, turns=1, errors=False, direct=False, audit=False):
    long,us,short=stack
    result={'agent':'opencode','pipeline_ok':pipeline,'timed_out':timeout,'fixture_files_sha256':{},'expected_turns':turns,
        'metrics':{'provider_usage':{'input_tokens':5},'settled':settled,'errors':[
            {'timestamp':2900,'error':{'message':'UnsupportedContentType'}}] if errors else []}}
    cur=iter(artifacts);reads=[]
    def get(path):
        if path.name == 'result.json':return json.dumps(result)
        if path.name == 'grading.json':return '{}'
        assert path == Path('trial/runtime/native/usage.json')
        index=min(len(reads),len(artifacts)-1)
        reads.append(path.name)
        data=artifacts[index]
        return data if isinstance(data,str) else json.dumps(data)
    with patch.object(Path,'is_file',return_value=True),patch.object(Path,'read_text',autospec=True,side_effect=get),patch.object(long,'json_lines',return_value=()):
        try:
            if direct:row=us.project_usage(Path('trial'),result,result['metrics'])
            elif audit:row=long.audit_trial(Path('trial'),'opencode',turns)
            else:row=long.read_trial(Path('trial'),'case','opencode',1)
        except (ValueError,KeyError,TypeError,AttributeError) as ex:row=[type(ex).__name__,str(ex)]
    return row,len(reads)
def sample(comp,finish,token=8,created=1000):
    return {'compaction_messages':comp,'assistant_messages':[{'finish':finish,'time':{'created':created},'tokens':{'input':token,'cache':{'read':0,'write':0}}}]}
one,two,three=sample(1,'stop'),sample(2,'error'),sample(3,'stop',21)
def show(data):
    row,n=data
    return [n,row['usage_complete'],row['audit']['compactions'],row['audit']['peak_provider_input_tokens'],row['tokens']['input_tokens']]
for case in [[one,two,three],[{},one,three]]:
    print('changed:',show(shot(old,case)),show(shot(new,case)))
assert show(shot(old,[one,two,three]))==[3,False,3,21,None]
assert show(shot(new,[one,two,three]))==[1,True,1,8,5]
assert show(shot(old,[{},one,three]))==[3,True,3,21,5]
assert show(shot(new,[{},one,three]))==[1,False,None,None,None]
count=0
for data,flags,turns in itertools.product([one,two,None,{},[],{'assistant_messages':[]},'bad-json',{'assistant_messages':None},13],itertools.product([False,True],repeat=4),[1,2]):
    opts=dict(zip(['pipeline','timeout','settled','errors'],flags));opts['turns']=turns
    for entry in [{},{'direct':True},{'audit':True}]:
        a,na=shot(old,[data],**opts,**entry);b,nb=shot(new,[data],**opts,**entry)
        assert json.dumps(a)==json.dumps(b),(a,b,opts,entry)
        assert nb <= na and nb<=1
        if entry:assert na==nb
        count+=1
print('unchanged byte-serialized rows or same exceptions:',count)
