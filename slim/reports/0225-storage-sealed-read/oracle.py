"""ARCH61 independent physical-file fixture. Run from source; no database writes."""
import hashlib
import json
from uuid import UUID

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def encode(fields):
    return json.dumps(fields, ensure_ascii=False, separators=(',',':')).encode()

def per_file(format_name, n):
    frames = b''.join(encode({'id':str(UUID(int=256+i)),'seq':i,'record':{'n':i,'text':'я'*(i%7*71)}})+b'\n' for i in range(1,n+1))
    fields = {'format':format_name,'scope':str(UUID(int=1)),'log':str(UUID(int=2)),'generation':str(UUID(int=3)),'head':f'{n:016x}','end':'0'*16,'prefix':sha(frames)}
    length=len(encode(dict(fields,seal='0'*64)))+1+len(frames)
    fields['end']=f'{length:016x}'
    raw=encode(dict(fields,seal=sha(encode(fields))))+b'\n'+frames
    assert len(raw)==length
    return length,sha(raw)

layouts = [('jsonl-aggregate/v1',4096,[0,1,2,9,10,19,64]), ('jsonl-execution-log/v1',2,[0,1,2])]
if __name__=='__main__':
    for name,cap,counts in layouts:
        for rows in counts:
            length,digest=per_file(name,rows)
            print(f'        ("{name}", {cap}, {rows}, {length}, "{digest}"),')
