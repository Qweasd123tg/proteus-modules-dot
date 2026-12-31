import json,subprocess,os,collections
from pathlib import Path
ROOT=Path.cwd()
binary=ROOT/'restored/extensions-target/release/markdown-render'
manifest=json.loads((ROOT/'restored/Proteus-desktop-extensions/packages/markdown-render/extension.json').read_text())
hello={"type":"hello","protocol":manifest["protocol"],"features":manifest["required_features"],"workspace":"","server":{"origin":"","token":""}}
theme={"foreground":"#e6e6e6","background":"#161616","muted":"#999999","border":"#444444","accent":"#5fafff","danger":"#ff7777","surface":"#222222","surface_alt":"#2a2a2a","font_family":"Sans","font_family_mono":"Monospace"}
env={**os.environ,"XDG_CONFIG_HOME":str(ROOT/'w-readiness/config')}
def walk(n):
 yield n
 if n.get('type')=='setting_row':yield from walk(n['control'])
 for child in n.get('children',[]):yield from walk(child)
 for tab in n.get('tabs',[]):
  for child in tab.get('children',[]):yield from walk(child)
for count in [0,20,100,500,1000,1800]:
 # Distinct prose portions separated by ordinary fenced Rust; last prose large
 source=''.join(f'Section {i} explanatory prose.\n\n```rust\nlet row_{i} = {i};\n```\n\n' for i in range(count)) + ('Final section of a streamed response, ' * 4000)
 req={"type":"render","context":"fixture","view":f"w{count}","surface":"content","content":{"language":"markdown","source":source,"context":{"languages":["mermaid","latex"],"theme":theme},"source_revision":1}}
 proc=subprocess.run(['taskset','-c','4',str(binary)],cwd=ROOT/'w-readiness',env=env,input=json.dumps(hello)+'\n'+json.dumps(req)+'\n',capture_output=True,text=True,timeout=12)
 replies=[json.loads(s) for s in proc.stdout.splitlines()]
 found=next((r for r in replies if r.get('view')==req['view']),None)
 if not found or found.get('type')!='view':
  print(count,'error',found,proc.stderr[:150]);continue
 root=found['root'];nodes=list(walk(root));rich=[n for n in nodes if n.get('type')=='rich_text']
 print(count,'source',len(source),'wire',len(proc.stdout),'nodes',len(nodes),'rich',len(rich),'last-rich',len(rich[-1].get('html','')) if rich else 0,collections.Counter(n.get('type') for n in nodes))
 # Preserve producer shape only, never large text except final async fixture
 for n in rich:
  n['html'] = n.get('html','') if n is rich[-1] else "<p>Short prepared section</p>"
 (ROOT/'w-readiness'/f'root-{count}.json').write_text(json.dumps(root,separators=(',',':')))
