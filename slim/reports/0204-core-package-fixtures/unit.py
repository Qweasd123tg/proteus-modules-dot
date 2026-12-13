#!/usr/bin/env python3
"""Run the two stock Core Python suites forbidding every real process and network request."""
import hashlib, io, json, os, sys, unittest
from contextlib import redirect_stderr
from pathlib import Path

root = Path(sys.argv[1]).resolve()
scripts = root / "scripts"
sys.path.insert(0,str(scripts))
os.chdir(scripts)
def guard(event,args):
    if event in ("subprocess.Popen","os.system","os.exec","socket.connect","socket.getaddrinfo"):
        raise AssertionError(event)
sys.addaudithook(guard)
import test as runner
import build_module
import test_conformance_selection as suite
import test_build_module_paths as other
assert Path(runner.__file__).resolve()==scripts/'test.py'
assert Path(build_module.__file__).resolve()==scripts/'build_module.py'
seen=[]
base=runner.main
def observe(args):
    seen.append([args,dict(sorted(runner.test_env().items()))])
    return base(args)
runner.main=observe
class Result(unittest.TextTestResult):
    def startTest(self,test):
        super().startTest(test)
        names.append(test.id())
    def addSubTest(self,test,sub,err):
        super().addSubTest(test,sub,err)
        subtests.append(str(sub))
def digest(objs):
    return hashlib.sha256(json.dumps(objs,sort_keys=True).encode()).hexdigest()
for m in [other,suite]:
    names=[];subtests=[]
    group=unittest.defaultTestLoader.loadTestsFromModule(m)
    stream=io.StringIO()
    with redirect_stderr(io.StringIO()):
        result=unittest.TextTestRunner(stream=stream,resultclass=Result).run(group)
    if not result.wasSuccessful():
        print(stream.getvalue())
        raise SystemExit(1)
    print(f"{m.__name__}: {len(names)} passed; {len(subtests)} subtests. Method IDs SHA256 {digest(names)}")
print("Observed runner.main(args) successful and failure calls",len(seen),"argv + supplied env SHA256",digest(seen))

