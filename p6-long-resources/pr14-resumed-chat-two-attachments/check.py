"""Local-only test of two PNG turns through Core HTTP and two full restarts."""
from http.client import HTTPConnection
import argparse, base64, contextlib, hashlib, json, pathlib, secrets, select, shutil, struct, subprocess, tempfile, tomllib, urllib.parse, zlib
from pathlib import Path
P={
'jsonl':('df224f14a01ac24aaa480e3d6ebd897963753366','341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b','9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06'),
'sqlite':('be97b2d7444449c40cf0aee8de2aaa33bad0b887','0ea1b4a50090b5fea3d26d9f3e377508d874bf3496194df178431f1876c44433','40374f06931e9e40d13928d7b974e2247152281a53f92e83a02ced4727237c6c')}
REF='2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c'
SRC='b346c10cfdef6957dfdbd522376a799947413a842a1e77a79bd34a0c0f405cf9'
def sha(v): return hashlib.sha256(v).hexdigest()
def pin(path,wanted):
    with path.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==wanted
def room(root):
    for p in [root,'/tmp']: assert shutil.disk_usage(p).free >= 2**31,'capacity floor'
def png(rgb):
    def chunk(k,v):return struct.pack('>I',len(v))+k+v+struct.pack('>I',zlib.crc32(k+v)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',1,1,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b'\0'+bytes(rgb)))+chunk(b'IEND',b'')
@contextlib.contextmanager
def instance(cli,root,cfg,serial):
    room(root)
    key=secrets.token_hex(24)
    env={k:str(root) for k in ['HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME','XDG_STATE_HOME','PROTEUS_HOME','TMPDIR']}
    env.update(PATH='/usr/bin:/bin',TZ='UTC',LANG='C')
    args=[str(cli),'--config',str(cfg),'--cwd',str(root),'--new-session','server','http','--host','127.0.0.1','--port','0','--token',key,'--ready-stdout']
    with (root/f'server-{serial}.log').open('xb') as err, subprocess.Popen(args,env=env,cwd=root,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=err) as p:
        try:
            assert select.select([p.stdout],[],[],15)[0], 'no readiness'
            ready=json.loads(p.stdout.readline()); url=urllib.parse.urlsplit(ready['origin'])
            assert ready['type']=='http_ready' and url.hostname=='127.0.0.1'
            def http(method,route,body=None):
                room(root)
                c=HTTPConnection('127.0.0.1',url.port,timeout=18)
                try:
                    c.request(method,route,body=None if body is None else json.dumps(body),headers={'Content-Type':'application/json','Authorization':'Bearer '+key})
                    r=c.getresponse(); raw=r.read(2**20); mt=r.getheader('Content-Type','').split(';')[0]
                    assert r.status==200,(r.status,raw[:240])
                    if mt=='image/png': return raw
                    assert mt=='application/json', mt
                    obj=json.loads(raw)
                    if isinstance(obj,dict) and 'ok' in obj: assert obj['ok'],str(obj.get('error','HTTP response not OK'))[:450]
                    return obj
                finally: c.close()
            yield http
            assert http('POST','/request',{'type':'shutdown','id':'stop'})['ok']
            assert p.wait(timeout=12)==0,'Core exit code'
        finally:
            if p.poll() is None:
                p.terminate()
                try:p.wait(timeout=5)
                except subprocess.TimeoutExpired:p.kill();p.wait()
def run(a):
    tree,cli_sha,worker_sha=P[a.kind]
    for p,h in [(a.cli,cli_sha),(a.storage,worker_sha),(a.reference,REF)]:pin(p,h)
    raw=subprocess.check_output(['git','-C',str(a.source),'show',tree+':examples/configs/proteus.one-component.example.toml'])
    assert sha(raw)==SRC
    root=a.root.absolute();room(root.parent);root.mkdir(mode=0o700)
    cfg=tomllib.loads(raw.decode());assert cfg['active_provider']=='fake' and cfg['providers']['fake']['provider']=='fake'
    cfg.pop('instructions');cfg['tools']['enabled']=[]
    cfg['components']['reference-agent']['command']=str(a.reference.resolve())
    st=cfg['components']['session-storage'];st['command']=str(a.storage.resolve())
    assert st['exports']['session_storage']=={'jsonl':{}};st['exports']['session_storage']={a.kind:{}}
    cfg['modules']['session_storage']=a.kind
    # This is the shipped process-model image_probe, configured as in the exact
    # Core execution_boundary/images.rs config(true); the text-only fake is not altered.
    fixture_files={'crates/proteus-core/tests/fixtures/process_model.py':'2519f272ced17babb3e5e01575fae46ef9af232381ad4e7f0df7952270f1cb0e',
                   'examples/modules/component_runtime.py':'1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048'}
    for rel,expected in fixture_files.items():
        original=subprocess.check_output(['git','-C',str(a.source),'show',tree+':'+rel]);assert sha(original)==expected
        target=root/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(original)
    cfg['active_provider']='vision';cfg['providers']={'vision':{'provider':'vision','model':'fixture','stream':True}}
    cfg['modules']={'workflow':'coding.single_loop','policy':'allow_all','session_storage':a.kind}
    cfg['components']={'session-storage':st,'workflow':{'command':str(a.reference.resolve()),'exports':{'workflow':{'coding.single_loop':{}},'policy':{'allow_all':{}}}},
                       'vision':{'command':'/usr/bin/python3','args':['-B',str(root/'crates/proteus-core/tests/fixtures/process_model.py')],'exports':{'model':{'vision':{}}}}}
    caps={'supports_'+k:k in ['tools','system_role','developer_role','streaming','image_input'] for k in ['tools','system_role','developer_role','streaming','image_input','file_input','json_schema','cache_hints','freeform_tools','reasoning_config','parallel_tool_calls','compaction']}
    caps.update(provider_hosted_tools=[],max_input_tokens=16000,max_output_tokens=2048)
    msg={'id':'e1cd8508-cac3-42cb-b190-4cbb74bd1f8f','role':'Assistant','phase':None,'name':None,'tool_call_id':None,'metadata':None,'parts':[{'part_id':'a76ebebf-f212-415a-b0dc-b51cb0185886','provenance':'model','scope':'conversation','payload':{'Text':{'text':'fixture'}}}]}
    cfg['module_config']={'model':{'vision':{'descriptor':{'adapter_id':'vision-probe','capabilities':caps,'hosted_tools':[]},'mode':'image_probe','capture_path':str(root/'requests.jsonl'),'terminal':{'kind':'response','response':{'messages':[msg],'tool_calls':[],'finish_reason':'Stop','end_turn':None,'usage':None,'provider_metadata':None}}}}}
    path=root/'profile.json';path.write_text(json.dumps(cfg))
    blobs=[png([18,79,160]),png([206,64,47])]; ids=[sha(b) for b in blobs];assert ids[0]!=ids[1]
    names=['one.png','two.png'];texts=['First synthetic tile.','Second synthetic tile.']
    def grab(h,session,expected):
        q=urllib.parse.urlencode({'session_dir':session})
        rows=h('GET','/history?'+q); mine=[r for r in rows if r['role']=='user']
        assert [r['text'] for r in mine]==texts[:expected],[(r['role'],r['text'][:150]) for r in rows]
        assert [r['role'] for r in rows]==['user','assistant']*expected
        assert [r['text'] for r in rows if r['role']=='assistant']==[f'Images received: {i+1}' for i in range(expected)]
        for i,r in enumerate(mine):
            ref,=r['images']
            assert (ref['name'],ref['mime_type'],ref['id'])==(names[i],'image/png',ids[i])
            assert h('GET','/image?'+urllib.parse.urlencode({'session_dir':session,'path':ref['id']}))==blobs[i]
        return rows
    def send(h,s,i):
        assert h('POST','/send',{'session_dir':s,'id':f'turn-{i+1}','text':texts[i],'images':[{'name':names[i],'mime_type':'image/png','data':base64.b64encode(blobs[i]).decode()}]})['ok']
    cli=a.cli.resolve()
    with instance(cli,root,path,1) as h:
        s=h('POST','/new-session',{'id':'create'})['output']['session_dir'];assert Path(s).is_relative_to(root)
        send(h,s,0);first=grab(h,s,1)
    with instance(cli,root,path,2) as h:
        assert h('POST','/resume',{'id':'resume-a','session_dir':s})['ok'];assert grab(h,s,1)==first
        send(h,s,1);both=grab(h,s,2);assert both[:len(first)]==first
    with instance(cli,root,path,3) as h:
        assert h('POST','/resume',{'id':'resume-b','session_dir':s})['ok'];assert grab(h,s,2)==both
    journal=Path(s)/('journal.sqlite' if a.kind=='sqlite' else 'journal.jsonl');assert journal.is_file()
    requests=[json.loads(l) for l in (root/'requests.jsonl').read_text().splitlines()]
    assert [[p['payload']['Image']['image']['id'] for m in q['messages'] for p in m['parts'] if 'Image' in p['payload']] for q in requests]==[ids[:1],ids]
    out=dict(backend=a.kind,core_tree=tree,cli_sha256=cli_sha,worker_sha256=worker_sha,reference_sha256=REF,profile_source_sha256=SRC,local_model='shipped process_model.py image_probe',fixture_sha256=fixture_files,provider_observed_image_counts=[1,2],port='loopback',real_http_sessions_created=1,png_byte_lengths=list(map(len,blobs)),png_sha256=ids,clean_core_exits=3,normal_cold_resumes=2,final_rows_roles=[r['role'] for r in both],separate_turns_ordered=True,first_turn_unchanged=True,final_history_exact=True,final_both_image_bytes_verified=True)
    (root/'result.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--kind',choices=P,required=True)
    for k in ['cli','reference','storage','source','root']:a.add_argument('--'+k,required=True,type=Path)
    run(a.parse_args())
