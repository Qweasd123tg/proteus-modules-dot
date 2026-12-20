"""Real local pipe checks of the Desktop portable readiness scanner."""
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,sys.argv[3])
before, after = [runpy.run_path(p)['_read_ready_line'] for p in sys.argv[1:3]]
writer = """
import sys, time
mode=sys.argv[1]
if mode=='sleep':
    sys.stdout.write('{')
    sys.stdout.flush()
    time.sleep(15)
else:
    try:
        sys.stdout.buffer.write({
            'normal': b'{"type":"http_ready"}\\n',
            'carriage': b'{"type":"http_ready"}\\r\\n',
            'eof': b'{"type":"http_ready"}',
            'empty': b'',
            'exact': b'x'*65536+b'\\n',
            'long-line': b'x'*65537+b'\\n',
            'long-eof': b'x'*65537,
        }[mode])
        sys.stdout.flush()
    except BrokenPipeError:
        pass
"""
for _ in range(3):
    with TemporaryDirectory() as d:
        log=Path(d)/'backend.log'
        for mode in ('normal','carriage','eof','empty','exact','long-line','long-eof','sleep'):
            results=[]
            for fixed,read in enumerate((before,after)):
                with subprocess.Popen([sys.executable,'-c',writer,mode],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,encoding='utf-8') as p:
                    try:
                        value=read(p.stdout,log,timeout=.15 if mode=='sleep' else 3)
                    except RuntimeError as e:
                        value=str(e)
                        if mode=='sleep':
                            assert 'readiness timeout' in value
                        else:
                            assert fixed and mode.startswith('long-') and 'exceeds 65536 bytes' in value
                    finally:
                        p.stdout.close()
                        if p.poll() is None:
                            p.terminate()
                        p.wait(2)
                    results.append(value)
            if mode.startswith('long-'):
                assert len(results[0])>=65537 and results[0]!=results[1]
            else:
                assert results[0]==results[1],(mode,results)
                if mode=='exact':
                    assert len(results[0])==65537
print('24 paired real pipe cases; ordinary readiness and EOF preserved, oversized receipt fails without waiting for timeout')
