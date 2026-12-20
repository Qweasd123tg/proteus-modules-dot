import os, pathlib, subprocess, sys, tempfile

before, after, support = map(lambda p:pathlib.Path(p).resolve(),sys.argv[1:4])
with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp)
    driver=root/'driver'
    driver.write_text('#!/bin/sh\ntouch "$GUARD_MARKER"\nexit 9\n')
    driver.chmod(0o700)
    marker=root/'launched'
    env=dict(os.environ,PYTHONPATH=str(support),GUARD_MARKER=str(marker))
    env.pop('PYTHONOPTIMIZE',None)
    for flags,opt in [(['-O'],None),([], '1'),(['-OO'],None)]:
        run_env=env|({'PYTHONOPTIMIZE':opt} if opt is not None else {})
        for script in (before,after):
            out=root/'results'
            args=['--driver',driver,'--module',driver,'--binary',driver,'--storage',driver,'--output',out,'--repeats','0']
            r=subprocess.run([sys.executable,'-B',*flags,script,*map(str,args)],env=run_env,capture_output=True)
            assert not marker.exists()
            if script==before:
                assert r.returncode==0 and (out/'report.json').is_file(),r
                for p in out.iterdir():
                    p.unlink()
                out.rmdir()
            else:
                assert r.returncode==2 and b'requires Python assertions' in r.stderr and not out.exists(),r
                # Valid repeats also refuse before creating files or invoking a driver.
                r=subprocess.run([sys.executable,'-B',*flags,script,*map(str,args[:-1]),'1'],env=run_env,capture_output=True)
                assert r.returncode==2 and not out.exists() and not marker.exists(),r
    for script in (before,after):
        r=subprocess.run([sys.executable,'-B',script,'--help'],env=env,capture_output=True)
        assert r.returncode==0 and b'--counts' in r.stdout,r
print('Three optimized modes refuse early, normal help preserved')
