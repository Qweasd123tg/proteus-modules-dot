import json
from pathlib import Path
p=Path(__file__).parent
for name,n,w in [('large',1000,65536),('ordinary',12,0),('text',5000,0),('smallmeta',1000,64)]:
 with (p/f'{name}.json').open('w') as f:
  f.write('{"data":{"info":{"id":"s"},"messages":[')
  for i in range(n):
   if i:f.write(',')
   if i%2==0: row={'type':'user','text':'hello '*10}
   else:row={'type':'assistant','content':[{'type':'text','text':'answer '*10}]}
   if w:row['metadata']={'blob':'a'*w}; row['files']=[{'data':'b'*w}]
   json.dump(row,f,separators=(',',':'))
  f.write(']}}')
