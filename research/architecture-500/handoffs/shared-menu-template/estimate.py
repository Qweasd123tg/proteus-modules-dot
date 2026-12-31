import collections,copy,gzip,json,sys
raw=(gzip.open(sys.argv[1],"rb") if sys.argv[1].endswith(".gz") else open(sys.argv[1],"rb")).read(); x=json.loads(raw); rows=[]
def find(v):
 if isinstance(v,dict):
  if 'rows' in v and isinstance(v['rows'],list): rows.extend(v['rows'])
  else:
   for u in v.values():find(u)
 elif isinstance(v,list):
  for u in v:find(u)
find(x)
enc=lambda v:len(json.dumps(v,ensure_ascii=False,separators=(',',':')).encode())
# Exact structural groups preserve ordered field names and JSON leaf type.
def shape(v):
 if isinstance(v,dict):return ('dict',tuple((k,shape(u)) for k,u in v.items()))
 if isinstance(v,list):return ('list',tuple(map(shape,v)))
 return type(v).__name__
def leaves(v,p=()):
 if isinstance(v,dict):
  for k,u in v.items():yield from leaves(u,p+(k,))
 elif isinstance(v,list):
  for k,u in enumerate(v):yield from leaves(u,p+(k,))
 else:yield p,v

def access(v,path):
 for k in path:v=v[k]
 return v

def assign(v,path,u):
 access(v,path[:-1])[path[-1]]=u

groups=collections.defaultdict(list)
for r in rows:
 if 'menu' in r:groups[shape(r['menu'])].append(r)
assert json.dumps(x,ensure_ascii=False,separators=(",",":")).encode()==raw
original=copy.deepcopy(x); base=enc(x); templates=[]
for group in groups.values():
 if len(group)<2:continue
 menu=group[0]['menu']; var=[path for path,v in leaves(menu) if any(access(r['menu'],path)!=v for r in group[1:])]
 body=copy.deepcopy(menu)
 for path in var:assign(body,path,None)
 idx=len(templates); templates.append({'menu':body,'slots':var});
 print('group rows',len(group),'actions',len(menu),'slots',len(var),'template bytes',enc(templates[-1]))
 for r in group:
  bindings=[access(r['menu'],p)for p in var]
  old=r['menu']; rep={'id':idx,'args':bindings}; fields=[(('menu_ref',rep) if k=='menu' else (k,v)) for k,v in r.items()]; r.clear();r.update(fields)
  restored=copy.deepcopy(body)
  for path,val in zip(var,bindings):assign(restored,path,val)
  assert enc(restored)==enc(old) and json.dumps(restored,ensure_ascii=False)==json.dumps(old,ensure_ascii=False)
envelope={'root':x,'menu_templates':templates}; compact=enc(envelope)
for row in rows:
 if 'menu_ref' not in row:continue
 ref=row['menu_ref']; template=templates[ref['id']]; restored=copy.deepcopy(template['menu'])
 for path,val in zip(template['slots'],ref['args']):assign(restored,path,val)
 fields=[(('menu',restored) if k=='menu_ref' else (k,v)) for k,v in row.items()];row.clear();row.update(fields)
assert json.dumps(x,ensure_ascii=False,separators=(',',':')).encode()==raw
print('groups',len(groups),'templates',len(templates),'base',base,'menu refs + templates envelope',compact,'gain',base-compact,'root reconstruct byte exact')
