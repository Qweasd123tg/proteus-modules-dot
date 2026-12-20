import os, subprocess, sys
from pathlib import Path
from tempfile import TemporaryDirectory
before, after = map(lambda s: Path(s).resolve(), sys.argv[1:])
with TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root/'cargo').write_text('''#!/usr/bin/env python3
import json, os
from pathlib import Path
mode=os.environ["CASE"]
if mode=="diagnostic":
    os.write(1,b"helper: legacy filename \\xff\\n")
if mode=="broken":
    os.write(1,b'{"reason":"\\xff"}\\n')
Path("fixture-bin").touch()
for record in ({"reason":"compiler-artifact","target":{"name":"demo","kind":["bin"]},"profile":{"test":False},"executable":"fixture-bin"},{"reason":"build-finished","success":True}):
    os.write(1,(json.dumps(record)+"\\n").encode())
''')
    (root/'cargo').chmod(0o755)
    code='import runpy,sys,types; from pathlib import Path; sys.modules["sources"]=types.SimpleNamespace(resolve=None); print(runpy.run_path(sys.argv[1])["build_binary"](Path.cwd(),"demo","demo",[],None))'
    def run(path, case):
        e=dict(os.environ, CASE=case, PATH=f'{root}:'+os.environ['PATH'], PYTHONIOENCODING='utf-8')
        return subprocess.run([sys.executable,'-B','-c',code,path],cwd=root,env=e,capture_output=True,timeout=5)
    for _ in range(3):
        a,b=run(before,'clean'),run(after,'clean')
        assert a.returncode==b.returncode==0 and a.stdout==b.stdout and a.stderr==b.stderr==b''
        a,b=run(before,'diagnostic'),run(after,'diagnostic')
        assert 'UnicodeDecodeError' in a.stderr.decode() and a.returncode!=0
        assert b.returncode==0 and b.stdout.rstrip()==os.fsencode(root/'fixture-bin')
        assert b.stderr.decode()=='helper: legacy filename �\n'
        a,b=run(before,'broken'),run(after,'broken')
        assert all(r.returncode!=0 and not r.stdout and b'UnicodeDecodeError' in r.stderr for r in (a,b))
print("9 paired Core build invocations; mixed legacy stdout repaired, invalid UTF-8 structured output rejected")
