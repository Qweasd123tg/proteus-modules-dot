import json, os, subprocess, sys, tempfile
from pathlib import Path

before, after=map(lambda p: Path(p).resolve(), sys.argv[1:])
child=r"""
import ast, json, os, resource, runpy, signal, sys
from pathlib import Path
script, report, mode = sys.argv[1:]
report=Path(report)
ns=runpy.run_path(script)
save = ns.get('save_report')
if save is None:
    # Execute the exact original nested save body against the same arguments.
    code=ast.parse(Path(script).read_text())
    run=next(n for n in code.body if isinstance(n,ast.FunctionDef) and n.name=='run_benchmark')
    body=next(n for n in run.body if isinstance(n,ast.FunctionDef) and n.name=='save')
    exec(compile(ast.Module(body=[body], type_ignores=[]),script,'exec'),ns)
    def save(path,record):
        ns.update(output=path.parent,report=record)
        ns['save']()
save(report, {"status":"running", "phases": ["warmup"]})
os.chmod(report,0o640)
first=report.read_bytes()
if mode=="limit":
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE,(1024,1024))
    try:
        save(report, {"status":"complete", "evidence":"x"*9000})
    except OSError as error:
        assert error.errno==27,error
    else:
        raise AssertionError("expected partial write to fail")
    print("preserved" if report.read_bytes()==first else "truncated")
else:
    save(report,{"status":"complete", "phases":["warmup","restore"], "note":"готово"})
    assert report.read_bytes() == (json.dumps({"status":"complete","phases":["warmup","restore"],"note":"готово"},indent=2)+chr(10)).encode()
    assert report.stat().st_mode&0o777==0o640
    print("complete")
assert list(report.parent.iterdir())==[report]
"""
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp,"report.json")
    for _ in range(3):
        for mode, outputs in [("normal",("complete","complete")),("limit",("truncated","preserved"))]:
            for script, output in zip((before,after),outputs):
                got=subprocess.check_output([sys.executable,"-B","-c",child,script,path,mode],text=True,timeout=5)
                assert got.strip()==output,(script,mode,got)
                path.unlink()
print("6 paired real publication subprocesses: normal report byte/mode parity; pressure retains the previous checkpoint")
