import json,subprocess,os,collections
from pathlib import Path
ROOT=Path.cwd()
binary=ROOT/'restored/extensions-target/release/markdown-render'
manifest=json.loads((ROOT/'restored/Proteus-desktop-extensions/packages/markdown-render/extension.json').read_text())
hello={"type":"hello","protocol":manifest["protocol"],"features":manifest["required_features"],"workspace":"","server":{"origin":"","token":""}}
theme={"foreground":"#e6e6e6","background":"#161616","muted":"#999999","border":"#444444","accent":"#5fafff","danger":"#ff7777","surface":"#222222","surface_alt":"#2a2a2a","font_family":"Sans","font_family_mono":"Monospace"}
env={**os.environ,"XDG_CONFIG_HOME":str(ROOT/'w-child-noop/config')}
def walk(n):
 yield n
 if n.get('type')=='setting_row':yield from walk(n['control'])
 for child in n.get('children',[]):yield from walk(child)
 for tab in n.get('tabs',[]):
  for child in tab.get('children',[]):yield from walk(child)
for count in [1,8,64]:
 source=''.join(f'~~~mermaid\nflowchart LR\nA{i} --> B{i}\n~~~\n\n' for i in range(count))+'Trailing prose.'
 req={"type":"render","context":"fixture","view":f"w{count}","surface":"content","content":{"language":"markdown","source":source,"context":{"languages":["mermaid","latex"],"theme":theme},"source_revision":1}}
 nxt={**req,"content":{**req["content"],"source":source+" More text.","source_revision":2}}
 proc=subprocess.run(['taskset','-c','4',str(binary)],cwd=ROOT/'w-child-noop',env=env,input=json.dumps(hello)+'\n'+json.dumps(req)+'\n'+json.dumps(nxt)+'\n',capture_output=True,text=True,timeout=12)
 replies=[json.loads(s) for s in proc.stdout.splitlines() if s]
 roots=[r['root'] for r in replies if r.get('view')==req['view'] and r.get('type')=='view']
 sets=[[n for n in walk(root) if n.get("type")=="content"] for root in roots]
 print(count,'source',len(source),'roots',len(roots),'children',[len(x) for x in sets])
 assert len(sets)==2 and sets[0]==sets[1] and len(sets[0])==count, (sets,proc.stderr)
 (ROOT/'w-child-noop'/f'sources-{count}.json').write_text(json.dumps(sets[0],ensure_ascii=False))
