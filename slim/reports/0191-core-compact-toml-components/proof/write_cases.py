"""Pure profile constructors retained from ARCH34. No file or process operations."""
from copy import deepcopy as clone
import json, tomllib
def enc(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def toml(x):
 if isinstance(x,dict):return '{'+', '.join(enc(k)+' = '+toml(v) for k,v in x.items())+'}'
 if isinstance(x,list):return '['+', '.join(map(toml,x))+']'
 assert x is not None
 return enc(x)
def encode(x,ext):
 if ext=='json':return json.dumps(x,ensure_ascii=False,indent=2)+'\n'
 text='# untouched source\n'+''.join(enc(k)+' = '+toml(v)+'\n' for k,v in x.items())
 assert tomllib.loads(text)==x
 return text
def preset(model):return {'provider':'fake','model':model}
presets={'main':preset('large'),'cheap':preset('small'),'equal':preset('small'),'э/~':preset('test')}
def role(c,**kw):return {'name':'fixed','description':'specific','config':c,**kw}
def ctl(roles):return {'surface':'task','roles':roles}
def configure(r,depth):
 sibling=role({},model='main'); sibling['name']='sibling'
 r=clone(r)
 r['config'].update(permissions={'mode':'plan'},tools={'enabled':['read_file']},runtime={'model_timeout_ms':44444})
 selected=['fixed']
 wrapper={'agent_control':ctl([sibling,r])}
 if depth:
  selected=['upper/~я','fixed']
  wrapper={'agent_control':ctl([sibling,{'name':'upper/~я','description':'outer','config':wrapper}])}
 return dict(model='main',models=presets,module_config={'model':{'fake':{'implementation':'fake'}}},**wrapper),selected
