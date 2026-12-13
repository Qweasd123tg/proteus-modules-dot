from probe import *
from collections import Counter
import math
exe=sys.argv[1]
stock=['simple','repo_aware','codex_context']
default='ParseId parseID core_one'
wire_out=[]
cases={}
tot=Counter()
def record(name,scope,cfg,reply,**kwargs):
 wire=[]
 req,final,trace=run(exe,scope,cfg,reply,wire=wire,**kwargs)
 label=f'{scope}/{name}'
 assert label not in cases
 assert len(wire)==len(req)+2
 assert all(i.get('id')==f'm:1:{n}' for n,i in enumerate(trace[:-1],1))
 tot['processes']+=1;tot['host_calls']+=len(req)
 if 'error' not in final:
  data=final['result']['result'];chunks=data['chunks']
  assert data['token_estimate']==sum(len(x['content'].encode())//4+1 for x in chunks)
  expected=None if scope=='simple' else f"{scope} context: {len(cfg['providers'])} configured source entries, {len(chunks)} retained chunks"
  assert expected==data['summary'],(expected,data)
  assert all(c['render_mode'] in {'verbatim','source_annotated'} for c in chunks)
  assert all(c['metadata']['context_profile']=='codex_context' for c in chunks if scope=='codex_context')
  tot['success']+=1
  kind='ok'
 else:
  chunks=None
  kind=str(final['error']['code']);tot[kind]+=1
  assert kind in ('-32800','-32000'),final
 wire_out.extend(wire)
 cases[label]=dict(calls=len(req),code=kind,wire_hash=hashlib.sha256(b''.join(wire)).hexdigest())
 return req,final.get('error'),chunks
def fixture(a,n):
 x=a['provider_id']
 if x=='lookup':return [chunk('hit','X',score=None,path='test.py',metadata={'from':'index'})]
 if x=='notes':return [chunk('memory','M',score=0.125,metadata={'p':{'nested':[12,None,'☕']}})]
 return [chunk('repo_aware:supplied','{"item":"🌱"}\n',.875,metadata={'context_profile':'before','shape':[2,None,True]},render_mode='verbatim'),chunk('plain','annotated',None,metadata=['plain',5])]
def spec(scope):
 base={'search_provider':'lookup','memory_provider':'notes','max_search_results':3}
 return base if scope=='simple' else base|{'providers':['memory','search','my-plugin','my-plugin','environment'],'memory_limit':3}
def src(chunks):return [x['source'] for x in chunks]
def ids(req):return [x['provider_id'] for x in req]
def metadata(req):return [x['metadata'] for x in req]
for scope in stock:
 simple=scope=='simple'
 codex=scope=='codex_context'
 cfg=spec(scope)
 pre=[] if codex else ['task' if simple else 'repo_aware:task']
 want=['notes','lookup'] if simple else ['notes','lookup','lookup','my-plugin','my-plugin']
 q,err,c=record('order-and-typed-mode',scope,cfg,fixture)
 assert ids(q)==want and err is None
 m=metadata(q)
 assert m[0]==dict(text=default,limit=5 if simple else 3)
 for got,text in zip(m[1:2] if simple else m[1:3],[default] if simple else ['ParseId','core_one'],strict=True):
  assert got==dict(text=text,cwd='/synthetic/arch18',ends_with=[],starts_with=[],max_results=3 if simple else 2,use_case='simple_context' if simple else 'repo_aware_context'),got
 assert m[3:]==([] if simple else [None,None])
 if simple:
  assert src(c)==['task','memory','hit'] and math.isclose(c[1]['score'],.125) and c[-1]['score'] is None
 else:
  assert src(c)==pre+[scope+':memory',scope+':search:hit']+[scope+':supplied','plain']*2+[scope+':environment'],src(c)
  assert math.isclose(c[len(pre)]['score'],.7,abs_tol=1e-6)
  assert math.isclose(c[len(pre)+1]['score'],.55,abs_tol=1e-6)
  assert c[len(pre)+1]['metadata']['query']=='ParseId'
  assert [x['render_mode'] for x in c[-5:]]==['verbatim','source_annotated']*2+['verbatim' if codex else 'source_annotated']
  assert c[-5]['content']=='{"item":"🌱"}\n' and c[-5]['metadata']['shape']==[2,None,True]
  assert c[-4]['metadata']==({'context_profile':'codex_context'} if codex else ['plain',5])
 for cause in ('user','timeout','shutdown'):
  q,err,c=record('cancel-'+cause,scope,cfg,fixture,cancel=cause)
  assert err=={'code':-32800,'message':'canceled'} and ids(q)==want,(cause,q,err)
 for fail in (['notes','lookup'] if simple else ['notes','lookup','my-plugin']):
  q,err,c=record('fault-'+fail,scope,cfg,fixture,fail=fail)
  if fail=='lookup':
   sentinel=[r for r in c if r['source'].endswith(':search_error')]
   assert ids(q)==want and len(sentinel)==1 and err is None
   assert sentinel[0]['content']=='Workspace search was skipped: JSON-RPC error -32000: fixture failure lookup'
   assert math.isclose(sentinel[0]['score'],.05,abs_tol=1e-6)
  else:assert err==dict(code=-32000,message='JSON-RPC error -32000: fixture failure '+fail) and ids(q)==want[:want.index(fail)+1],err
 for illegal in [True,False]:
  q,err,c=record('strict-'+str(illegal),scope,cfg if illegal else cfg|{'new_unexpected_field':1},fixture,invalid={'new_unexpected_field':1} if illegal else None)
  assert q==[] and err['code']==-32000 and 'new_unexpected_field' in err['message']
 q,err,c=record('providers-absent',scope,{} if simple else {'providers':['memory','search']},fixture)
 assert q==[] and src(c)==pre
 q,err,c=record('disabled-search',scope,cfg|{'max_search_results':0},fixture)
 assert ids(q)==[p for p in want if p!='lookup'] and err is None
 q,err,c=record('search-invalid',scope,cfg,lambda a,n:[chunk()|{'unexpected':True}] if a['provider_id']=='lookup' else fixture(a,n))
 assert not err and len([x for x in c if x['source'].endswith(':search_error')])==1
 if simple:continue
 q,err,c=record('memory-zero',scope,cfg|{'memory_limit':0},fixture)
 assert ids(q)==want and metadata(q)[0]['limit']==0
 q,err,c=record('external-invalid',scope,{'providers':['third','other']},lambda a,n:[chunk()|{'unexpected':True}])
 assert ids(q)==['third'] and err['code']==-32000 and 'unknown field' in err['message']
 q,err,c=record('custom-unknown-mode',scope,{'providers':['third']},lambda a,n:[chunk(render_mode='unsupported')])
 assert ids(q)==['third'] and err['code']==-32000 and 'unsupported' in err['message']
 q,err,c=record('json-numbers',scope,{'providers':['third']},lambda a,n:[chunk(source='repo_aware:supplied',metadata={'n':18446744073709551615,'i':-9007199254740993,'precise':1.23456789101112,'meta_render_mode':'verbatim'})])
 assert c[-1]['metadata']['n']==18446744073709551615 and c[-1]['metadata']['i']==-9007199254740993 and c[-1]['render_mode']=='source_annotated'
 q,err,c=record('search-blank',scope,cfg,fixture,text='  ')
 assert ids(q)==['notes','my-plugin','my-plugin'] and err is None
 q,err,c=record('search-unicode-trunc',scope,cfg,fixture,text=' Ж🦀'*43+' ')
 assert ids(q)==['notes','lookup','my-plugin','my-plugin'] and q[1]['metadata']['text']==(' Ж🦀'*43).strip()[:80]
 q,err,c=record('search-cap',scope,cfg|{'max_search_results':2},lambda a,n:[chunk('hit','r'+str(n))] if a['provider_id']=='lookup' else fixture(a,n),text='Name1 Name2 Name3 Name4 Name5')
 assert ids(q)==want and [x['metadata']['text'] for x in q[1:3]]==['Name1','Name2']
 q,err,c=record('query-tuple',scope,cfg|{'max_search_results':4},lambda a,n:([chunk('file','body',path='a\nb'),chunk('file','b\nbody',path='a')] if a['provider_id']=='lookup' else fixture(a,n)))
 assert [x['path'] for x in c if ':search:' in x['source']]==['a\nb','a']
 for forced in (False,True):
  def mixed(a,n):
   return [chunk('low','a',.125),chunk('rules','🦀',.0625,metadata={'provider':'project_instructions' if forced else 'ordinary'}),chunk('high','😊',.875),chunk('tie','b😅',.875),chunk('last','é',.03125)]
  for cap in [0,1,2,3,4,5,6,7,8,9,10,11,12,15,16,17,18,19,20,999]:
   q,err,c=record('whole-utf8-budget-'+str(cap)+'-'+str(forced),scope,{'providers':['plugin'],'max_context_bytes':cap},mixed,text='X')
   assert ids(q)==['plugin']
   if forced and cap<4:
    assert err=={'code':-32000,'message':f'max_context_bytes ({cap}) cannot fit loaded project instructions (4 bytes)'},err
    continue
   rows=([chunk('repo_aware:task','X',1)] if not codex else [])+mixed(None,None)
   must=['rules'] if forced else []
   free=cap-(4 if forced else 0)
   keep=set(must)
   for x in sorted(rows,key=lambda z:-z['score']):
    n=len(x['content'].encode())
    if x['source'] not in keep and n<=free: keep.add(x['source']);free-=n
   assert [x['content'] for x in c]==[x['content'] for x in rows if x['source'] in keep],(scope,cap,forced,c)
   assert src(c)==[x['source'] for x in rows if x['source'] in keep]
 if not codex:
  q,err,c=record('repo-git-diff-is-external',scope,{'providers':['git_diff']},fixture)
  assert ids(q)==['git_diff'] and err is None
digest=hashlib.sha256(b''.join(wire_out)).hexdigest()
print('exe sha256',hashlib.sha256(Path(exe).read_bytes()).hexdigest())
print('counts',dict(tot),'frames',len(wire_out),'wire bytes',sum(map(len,wire_out)),'SHA256',digest)
outname=sys.argv[2]
Path(outname+'-matrix.wire').write_bytes(b''.join(wire_out))
Path(outname+'.json').write_text(json.dumps(dict(stats=tot,cases=cases,digest=digest),indent=2)+'\n')
