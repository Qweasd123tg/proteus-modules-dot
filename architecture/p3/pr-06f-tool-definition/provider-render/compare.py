#!/usr/bin/env python3
import hashlib,json,sys
from pathlib import Path
p,q=map(Path,sys.argv[1:]);a,b=p.read_bytes(),q.read_bytes()
assert a==b,'different serializer results'
frames=[json.loads(row) for row in a.splitlines()]
assert len(frames)==448
flat={tuple(k[:-1]):k[-1] for k in frames}; assert len(flat)==len(frames)
for key,v in flat.items():
 case,order,choice,cache,rich,p=key
 if rich:assert flat[(case,order,choice,cache,0,p)]==v
 if case in (1,2,3) and choice==0:
  tools=v['ok']['tools'];assert [z['name'] for z in tools]==(['one'] if case==1 else (['two','one'] if order else ['one','two']))
  assert 'unpublished' not in str(v)
  if p=='anthropic' and cache: assert 'cache_control' in tools[-1]
 if case==5 and choice==0 and p=='openai':assert any(t['type']=='web_search' for t in v['ok']['tools'])
 if case==5 and choice==0 and p=='anthropic':assert 'error' in v
 if case==4 and choice==0 and p=='anthropic':assert 'error' in v
 if case==4 and choice==0 and p=='openai': assert any(t['type']=='custom' for t in v['ok']['tools'])
print(len(frames),'identical results;',sum('error' in v for v in flat.values()),'errors;',hashlib.sha256(a).hexdigest())
