import ast, json, os, pathlib, signal, subprocess, sys, time, types
data = {variant: pathlib.Path(path).read_text()
        for variant, path in zip(("stock","fixed"), sys.argv[1:3])}
def run(source, variant, scenario):
    root=ast.parse(source)
    fn=next(node for node in root.body if getattr(node,"name",None)=="main")
    mode_loop=next(n for n in ast.walk(fn) if isinstance(n, ast.For) and isinstance(n.target,ast.Name) and n.target.id=="repeat")
    start=next(i for i,node in enumerate(mode_loop.body) if isinstance(node,ast.Assign) and node.targets[0].id=="command")
    end=next(i for i,node in enumerate(mode_loop.body) if isinstance(node,ast.Assign) and node.targets[0].id=="peak_rss_kib")
    excerpt=ast.Module(body=mode_loop.body[start+1:end],type_ignores=[])
    class Clock:
        def __init__(self): self.start=time.monotonic()
        def monotonic(self): return (time.monotonic()-self.start)*160
        def sleep(self,span): time.sleep(span)
    class Tree:
        def __init__(self,pid): self.pid=pid
        def sample(self): return {"processes":[self.pid]}
    def temporary_file(dir):
        return os.fdopen(os.memfd_create("owned-probe-stdio",os.MFD_CLOEXEC),"w+b")
    body=(
        'import os,sys,json,time\n'
        'scenario=sys.argv[1]; bucket="x"*524288\n'
        'if scenario in {"stderr","failure"}: sys.stderr.write(bucket+" SUFFIX\\n"); sys.stderr.flush()\n'
        'if scenario=="failure": raise SystemExit(7)\n'
        'print(json.dumps({"elapsed_ms":4.8,"padding":bucket if scenario=="stdout" else ""}),flush=True)\n'
    )
    env=dict(command=[sys.executable,"-B","-c",body,scenario],env=os.environ,
        work=pathlib.Path("/tmp"), tempfile=types.SimpleNamespace(TemporaryFile=temporary_file),
        subprocess=subprocess,Tree=Tree,time=Clock(),os=os,signal=signal,json=json)
    start_time=time.monotonic()
    try:
        exec(compile(excerpt,"journal-recovery/run.py","exec"),env)
    except BaseException as error:
        if variant=="stock":
            assert isinstance(error,TimeoutError),error
        else:
            assert scenario=="failure" and isinstance(error,RuntimeError),error
            assert str(error).endswith(" SUFFIX\n") and len(str(error))<=2000
    else:
        assert variant=="fixed" and scenario!="failure",env["measurement"]
        assert len(env["measurement"]["padding"])==(524288 if scenario=="stdout" else 0)
        assert env["measurement"]["elapsed_ms"]==4.8
    process=env["process"]
    assert process.poll() is not None
    if variant=="stock": process.stdout.close(); process.stderr.close()
    print(variant,scenario,process.returncode,round((time.monotonic()-start_time)*1e3),flush=True)
for scenario in ("stdout","stderr","failure"):
    for variant in ("stock","fixed"):
        run(data[variant],variant,scenario)
