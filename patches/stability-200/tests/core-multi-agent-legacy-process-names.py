import os, pathlib, shutil, subprocess, sys, tempfile, time

before, after = map(pathlib.Path, sys.argv[1:])
check = """
import runpy, sys
tree = runpy.run_path(sys.argv[1])['Tree'](int(sys.argv[2]))
first = tree.sample()
fresh = {p['pid']: p for p in first['processes']}
for pid in sys.argv[3:5]:
    row=fresh.get(int(pid))
    if row:
        assert row['Threads'] >= 1 and row['Rss'] > 0 and row['Pss'] > 0
    print(int(bool(row)))
"""
with tempfile.TemporaryDirectory() as tmp:
    names = [os.fsencode(tmp) + b"/sleep-clean", os.fsencode(tmp) + b"/sleep-\xff"]
    children=[]
    try:
        for name in names:
            shutil.copy2('/bin/sleep', name)
            children.append(subprocess.Popen([name, '30']))
        for _ in range(100):
            if all(os.readlink(os.fsencode(f'/proc/{p.pid}/exe'))==name for p,name in zip(children,names)):
                break
            time.sleep(.01)
        else:
            raise AssertionError("test binaries never became active")
        child_status = pathlib.Path(f'/proc/{children[1].pid}/status').read_bytes()
        assert b'sleep-\xff' in child_status
        args=[str(os.getpid()), *(str(p.pid) for p in children)]
        for _ in range(3):
            assert subprocess.check_output([sys.executable, '-B','-c',check,before,*args])==b'1\n0\n'
            assert subprocess.check_output([sys.executable, '-B','-c',check,after,*args])==b'1\n1\n'
    finally:
        for child in children:
            child.terminate()
            child.wait(timeout=5)
print("3 paired /proc measurements: normal process retained; non-UTF-8 process now contributes to RSS/PSS")
