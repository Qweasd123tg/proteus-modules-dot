import contextlib, gc, hashlib, io, json, pathlib, re, sys, types, weakref
baseline, patch, own_path = json.load(sys.stdin)
def change(source):
 rows=source.splitlines(keepends=True); last=0; out=[]
 parts=re.split(r"(?m)^@@ -([0-9]+),[0-9]+ \+([0-9]+),[0-9]+ @@[^\n]*\n",patch)
 for a,b,chunk in zip(parts[1::3],parts[2::3],parts[3::3]):
  sub=int(a)-1
  old=[l[1:] for l in chunk.splitlines(keepends=True) if l[:1] in (" -")]
  new=[l[1:] for l in chunk.splitlines(keepends=True) if l[:1] in (" +")]
  assert rows[sub:sub+len(old)]==old
  out.extend(rows[last:sub]);out.extend(new);last=sub+len(old)
 return "".join(out+rows[last:])
candidate=change(baseline)
fixture = """import json,sys
name, count, stop = sys.argv[1:]
for line in sys.stdin:
    cmd=json.loads(line)
    if cmd['type']=='hello':
        if stop == 'yes': raise SystemExit(7)
        print(json.dumps({'type':'fixture_hello','identity':name,'preview':not bool(cmd['workspace']),
                          'payload':'Ж'*int(count)},ensure_ascii=False),flush=True)
    elif cmd['type']=='render':
        assert cmd['surface']=='preview'
        print(json.dumps({'type':'view','view':'preview','session_dir':None,
                          'root':{'type':'text','text':'fixture within read-only trace'}},ensure_ascii=False),flush=True)
    elif cmd['type'] not in ('context','close'):
        raise AssertionError('unexpected request '+cmd['type'])
"""
class NoDirectory:
    def mkdir(self,*a,**kw): pass
class InertConfig:
    def __init__(self,*a,**kw):
        self.name="/synthetic-path-not-opened"
    def cleanup(self): pass
class Frame(dict): pass
def trial(source, flag, n, count, fail):
 d={"__file__":own_path+"/checkout/tests/wire.py","__name__":"_wire_sdk_fixture"}
 exec(compile(source,d["__file__"],"exec"),d)
 tracked=[]; previous=[]; read_count=0; scan_count=0
 class TrackedProcess(d["Process"]):
  def __init__(self,*args,**kw):
   previous.append(sum(size for ref,size in tracked if ref() is not None))
   super().__init__(*args,**kw)
  def close(self):
   super().close()
   self.wire=[Frame(item) for item in self.wire]
   for x in self.wire: tracked.append((weakref.ref(x),len(x.get("payload","").encode("utf-8"))))
 active=pathlib.Path(own_path)
 class PackageEntry:
  def __truediv__(self, filename):
   assert filename=="extension.json"
   return types.SimpleNamespace(exists=lambda:True)
 class Inventory:
  def iterdir(self):
   nonlocal scan_count
   scan_count+=1
   return iter([PackageEntry() for _ in range(n)])
 d["PACKAGES"]=Inventory()
 def load_readiness(path):
  nonlocal read_count
  read_count+=1
  return [(active,{"id":f"fixture-{i}", "protocol":1,"command":[sys.executable,"-B","-c",fixture,
                   str(i),str(count),"yes" if i==fail else "no"],
                   "surfaces":{"preview":{}} if i%2==0 else {}}) for i in range(n)]
 d["Process"]=TrackedProcess
 d["require_ready"]=load_readiness
 d["api_server"]=lambda: contextlib.nullcontext(types.SimpleNamespace(server_port=0))
 d["TEST_WIRE"]=NoDirectory()
 d["tempfile"]=types.SimpleNamespace(TemporaryDirectory=InertConfig)
 # Network API and real extension discovery are excluded. Actual subprocess byte
 # transport, close and exercise/reporting logic are the product's exact code.
 stdout=io.StringIO()
 with contextlib.redirect_stdout(stdout):
  try:
   result=d["main"]([flag] if flag else [])
   status=(result,None)
  except AssertionError as error:
   status=("AssertionError",str(error))
 assert read_count==1
 assert scan_count==(1 if "options.packages.iterdir()" in source and not flag and fail is None else 0)
 gc.collect()
 assert not any(ref() is not None for ref,_ in tracked)
 return stdout.getvalue(),status,max(previous,default=0), len(tracked)
fingerprint=hashlib.sha256(); trials=0
for flag in ("","--wire"):
 for n,size,fail in ((1,8,None),(10,14,None),(24,8192,None),(7,512,5)):
  left=trial(baseline,flag,n,size,fail); right=trial(candidate,flag,n,size,fail)
  assert left[:2]==right[:2],(n,flag,left[:2],right[:2])
  assert left[3]==right[3],(n,flag,left,right)
  if fail is not None: assert left[0]=="" and left[1][0]=="AssertionError"
  else: assert left[1]==(0,None)
  if flag: assert left[2]==right[2]
  elif n==24:
   assert right[2] <= 2*size*2 and left[2] > 25*size*2,(left[2],right[2])
   print(f"{n} packages, {left[3]} frames; completed live payload bytes before next process {left[2]} -> {right[2]}")
  fingerprint.update(left[0].encode())
  trials+=1
print(f"{trials} original/candidate actual inert child stdio pairs; exact CLI/error outputs SHA256 {fingerprint.hexdigest()}")
