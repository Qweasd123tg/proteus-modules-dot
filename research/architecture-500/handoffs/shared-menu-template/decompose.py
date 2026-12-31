import json,collections,sys,gzip
for p in sys.argv[1:]:
 x=json.load(gzip.open(p,'rt') if p.endswith('.gz')else open(p));rows=[]
 def find(v):
  if isinstance(v,dict):
   if 'rows' in v and isinstance(v['rows'],list):rows.extend(v['rows'])
   else:
    for u in v.values():find(u)
  elif isinstance(v,list):
   for u in v:find(u)
 find(x);enc=lambda v:len(json.dumps(v,ensure_ascii=False,separators=(',',':')).encode());menus=[r['menu']for r in rows if 'menu'in r];mf=sum(enc({'menu':m})-1 for m in menus);b=enc(x);print(p,'rows',len(rows),'menu arrays',len(menus),'menu actions',sum(map(len,menus)),'menu fields bytes',mf,'wire bytes',b,'without menus',b-mf,'menu ratio',mf/b,'action top-level keys bytes',sum(sum(sum(len(k.encode())+3 for k in a)for a in m)for m in menus),'menu counts',collections.Counter(map(len,menus)))
