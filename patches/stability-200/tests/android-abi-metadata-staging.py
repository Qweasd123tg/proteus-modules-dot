"""Run exact final ABI metadata publication with a real filesystem write limit."""
import ast, sys, subprocess, tempfile
from pathlib import Path
driver = """
import ast,resource,signal,sys
from pathlib import Path
from stat import S_IMODE
from tempfile import TemporaryDirectory
src=ast.parse(Path(sys.argv[1]).read_text())
out=Path(sys.argv[2])
manifest='new manifest'
lock='new lock'*1024
if sys.argv[3]=='limited':
    signal.signal(signal.SIGXFSZ,signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE,(4096,4096))
funcs=[x for x in src.body if isinstance(x,ast.FunctionDef) and x.name in ('write_changed','publish_changed')]
exec(compile(ast.Module(body=funcs+src.body[-(1 if funcs[0].name=='publish_changed' else 2):],type_ignores=[]),'source','exec'))
"""
for new,source in enumerate(sys.argv[1:3]):
    for _ in range(3):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            manifest=p/'Cargo.toml'; lock=p/'Cargo.lock'
            for path in manifest,lock:
                path.write_text('old '+path.name);path.chmod(0o640)
            old=[(path.read_bytes(),path.stat().st_ino) for path in (manifest,lock)]
            def launch(mode):
                return subprocess.run([sys.executable,'-B','-c',driver,source,d,mode],capture_output=True,timeout=5)
            failed=launch('limited')
            assert failed.returncode and b'File too large' in failed.stderr,failed
            if new:
                assert [(path.read_bytes(),path.stat().st_ino) for path in (manifest,lock)]==old
            else:
                assert manifest.read_text()=='new manifest' and lock.stat().st_size==4096
            assert not list(p.glob('.metadata-*'))
            assert launch('retry').returncode==0
            identity=[path.stat().st_ino for path in (manifest,lock)]
            assert manifest.read_text()=='new manifest' and lock.read_text()=='new lock'*1024
            assert launch('unchanged').returncode==0
            assert identity==[path.stat().st_ino for path in (manifest,lock)]
            assert all(path.stat().st_mode&0o777==0o640 for path in (manifest,lock))
print('3 paired filesystem regressions per edition: write failure, retry and no-op')
