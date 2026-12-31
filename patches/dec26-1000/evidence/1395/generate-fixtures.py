from pathlib import Path
import json
for n,b,k in [(1000,16,'ascii'),(1000,64,'escaped'),(16,65536,'ascii'),(16,65536,'escaped'),(4,1048576,'ascii'),(4,1048576,'escaped')]:
    text=('abcdefghijklmnopqrstuvwxyz'*((b+25)//26))[:b] if k=='ascii' else 'row\n\t"🦀 Ж\\'*(b//15+1)
    row={'type':'text','text':text,'single_line':False,'tone':'default','size':'normal','mono':False}
    raw=('{"type":"view","view":"text","root":{"type":"stack","children":['+', '.join([json.dumps(row,ensure_ascii=False)]*n)+']}}').encode()
    Path(f'{n}-{b}-{k}.json').write_bytes(raw)
