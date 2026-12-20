"""The exact Desktop wrapper reading mixed Cargo output over a real pipe."""
from pathlib import Path
import os, subprocess, sys, tempfile

driver = """
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
from cargo_binary import build_binary
p=build_binary(Path.cwd(),"demo","demo",[],Path.cwd()/"Cargo.toml")
assert p == Path.cwd()/"output"
"""
cargo = r"""
import json, os
case=os.environ['FIXTURE_CASE']
def emit(msg): print(json.dumps(msg),flush=True)
if case in ('prose','no-finish'):
    print('proc macro: загружена схема',flush=True)
if case=='malformed':
    print('  {"reason":',flush=True)
if case=='nonobject':
    print('[]',flush=True)
emit(dict(reason='compiler-artifact', manifest_path='Cargo.toml', executable='output', target=dict(name='demo',kind=['bin']),profile=dict(test=False)))
if case!='no-finish':
    emit(dict(reason='build-finished',success=True))
"""
folders=[str(Path(p).resolve()) for p in sys.argv[1:3]]
for _ in range(3):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        executable=root/'cargo'
        executable.write_text(f'#!{sys.executable}\n'+cargo)
        executable.chmod(0o700)
        (root/'output').touch()
        for case in ('normal','prose','malformed','nonobject','no-finish'):
            env=dict(os.environ,PATH=d+':'+os.environ['PATH'],FIXTURE_CASE=case)
            old,new=[subprocess.run([sys.executable,'-B','-c',driver,f],env=env,cwd=d,capture_output=True,timeout=5) for f in folders]
            want_old=0 if case=='normal' else 1
            want_new=0 if case in ('normal','prose') else 1
            assert (old.returncode,new.returncode)==(want_old,want_new),(case,old,new)
            if case=='prose':
                expected='proc macro: загружена схема\n'.encode()
                assert expected in old.stderr and new.stderr==expected
            else:
                assert old.stderr==new.stderr
print('15 paired Desktop wrapper runs: diagnostics retained; malformed, non-object and incomplete reports refused')
