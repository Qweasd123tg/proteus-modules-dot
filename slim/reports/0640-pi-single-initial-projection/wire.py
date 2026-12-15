"""python3 wire.py BEFORE AFTER [other prefixes ...]; real Pi launcher, synthetic host replies."""
from pathlib import Path
from hashlib import sha256
import json, os, re, select, subprocess, sys, tempfile

def message(n,role='User',payload=None):
    return dict(id='m'+str(n),role=role,phase=None,name=None,metadata=None,tool_call_id=None,
        parts=[dict(part_id='p'+str(n),scope='conversation',provenance='user' if role=='User' else 'model',
                    payload=payload or {'Text':{'text':'read the file'}})])

def trial(prefix,root,catalog):
    env=dict(PATH=os.environ['PATH'],HOME=str(root),PI_CODING_AGENT_DIR=str(root/'agent'),TZ='UTC',LANG='C.UTF-8')
    process=subprocess.Popen([prefix/'bin/proteus-pi-module'],cwd=root,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    def write(**args):
        process.stdin.write(json.dumps(dict(jsonrpc='2.0',**args))+'\n')
        process.stdin.flush()
    ids={}; frames=[]; summary={}
    def normalized(match):
        return ids.setdefault(match[0],'uid-'+str(len(ids)))
    def read():
        if not select.select([process.stdout],[],[],25)[0]: raise TimeoutError(catalog)
        line=process.stdout.readline()
        frames.append(re.sub(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}',normalized,line.replace(str(prefix),'<PREFIX>')))
        return json.loads(line)
    try:
        spec=dict(slot='workflow',module_id='pi_loop',contract_version='v1',composition='select_one',module_config=dict(catalog_provider=catalog),host_features=[])
        write(id='h:12:0',method='initialize',params=dict(component_id='pi-runtime',protocol_version='proteus.component/v1',exports=[spec]))
        assert read()['result']['exports'][0]['module_id']=='pi_loop'
        ref=dict(provider='go',model='deepseek-v4.1-flash') if catalog=='opencode-go' else dict(provider='openai_codex',model='gpt-6.1-sol')
        tool=dict(name='read',description='synthetic',input_schema=dict(type='object',properties=dict(path=dict(type='string')),required=['path']))
        call=dict(id='r1',name='read',args=dict(path='note'),surface='function',raw_arguments=None)
        observed=dict(call_id='r1',ok=True,output='test result',error=None,content=[],metadata=None)
        plans={'empty':[0,111],'user':[4,111],'anchor':[46,111],'replace':[46,111],'ack':[46,7],
               'tail':[6,111],'bad':[],'long':[46,111]}
        for ix,(case,expected) in enumerate(plans.items(),1):
            tag='h:12:'+str(ix)
            history=[message(0,'Assistant'),message(1)]
            if case=='empty':history=[]
            if case=='user':history=history[1:]
            if case=='tail':
                failure={**observed,'ok':False,'error':'failed 123'}
                history=[message(0,'Tool',dict(ToolResult=dict(result=failure)))]
                history[0].update(tool_call_id='r1');history[0]['parts'][0]['provenance']='tool'
            if case=='bad':history=[message(0,'Unknown')]
            if case=='long':history=[message(i,'User' if i%2 else 'Assistant') for i in range(2048)]
            runtime=dict(instructions=[],model_ref=ref,reasoning=dict(effort='high',summary=True),model_context=[dict(kind='usage',last_tokens=42)])
            params=dict(task=dict(cwd='/work',text='read the file'),history=history,runtime=runtime)
            write(id=tag,method='run',params={'export':dict(slot='workflow',module_id='pi_loop'),'params':params,
                  'lineage':dict(root_invocation_id=tag,parent_invocation_id=None,depth=0)})
            estimates=[];steps=0;acks=0;execs=0
            while True:
                row=read()
                if row['id']==tag:
                    if case=='bad':
                        assert row['result']['status']=='error' and not steps and not execs
                    else:
                        assert row['result']['result']['output']['text']=='done' and steps==2 and execs==1
                    assert estimates==expected,(case,estimates,expected)
                    summary[case]=estimates
                    break
                assert row['params']['invocation_id']==tag
                p=row['params']['params'];method=row['method']
                if method=='host.events.emit':ans={}
                elif method=='host.context.build':ans={'chunks':[]}
                elif method=='host.tools.select':ans={'output':{'tools':[tool]}}
                elif method=='host.context.prepare':
                    i=p['input'];estimates.append(i['token_estimate'])
                    if case=='tail' and steps==0:assert len(i['messages'])==2
                    if case=='replace' and steps==0:
                        ans=dict(output=dict(changed=True,messages=[message(93)],summary='compact',user_message_replacements=[]),target='new')
                    else:ans=dict(output=dict(changed=False,messages=i['messages']),target=None)
                elif method=='host.model.stream.start':
                    steps+=1
                    if case=='replace' and steps==1:assert p['request']['messages']==[message(93)]
                    if steps==2:assert p['request']['messages'][-1]['parts'][0]['payload']['ToolResult']['result']==observed
                    reply=dict(messages=[message("reply"+str(steps),'Assistant',{'ToolCall':{'call':call}} if steps==1 else {'Text':{'text':'done'}})],
                        tool_calls=[call] if steps==1 else [],finish_reason='ToolCalls' if steps==1 else 'Stop',usage=dict(input_tokens=100,output_tokens=8))
                    ans={'stream_id':'s'}
                elif method=='host.model.stream.next':ans=dict(type='response',response=reply)
                elif method=='host.history.checkpoint':
                    acks+=1;authorized=p['tool_results']
                    ans=dict(revision=1,history=p['history'],messages=[message(93)]) if case=='ack' and acks==1 else dict(revision=None)
                elif method=='host.tools.execute':
                    assert authorized[0]['execution_call']==p['call']
                    execs+=1;ans=observed
                else:raise AssertionError(method)
                write(id=row['id'],result=ans)
        process.stdin.close();assert process.wait(timeout=10)==0 and not process.stdout.read()
        data=''.join(frames).encode()
        return dict(scenarios=summary,frames=len(frames),bytes=len(data),sha256=sha256(data).hexdigest())
    finally:
        if process.poll() is None:process.kill();process.wait()

if __name__=='__main__':
    assert len(sys.argv)>=3
    with tempfile.TemporaryDirectory() as d:
        for catalog in ['openai-codex','opencode-go']:
            runs=[trial(Path(p).resolve(),Path(d),catalog) for p in sys.argv[1:]]
            assert all(r==runs[0] for r in runs),runs
            print(catalog,len(runs),json.dumps(runs[0]),flush=True)
