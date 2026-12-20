"""Run before/after Desktop build helpers under an ASCII Python locale."""
from pathlib import Path
import os, subprocess, sys, tempfile

runner = """
import os, sys
from pathlib import Path
sys.path[:0] = sys.argv[1:3]
from desktop_toolchain import needs_ghostty
from terminal_toolchain import _zig_stdout
assert sys.getfilesystemencoding() == 'ascii'
source = Path(sys.argv[3])
case = sys.argv[4]
if case.startswith('manifest'):
    print(needs_ghostty(source))
else:
    # The executable is a local stand-in for Zig that emits ordinary UTF-8 bytes.
    value = _zig_stdout(sys.executable, os.environ, '-c', 'import sys; sys.stdout.buffer.write(bytes.fromhex(sys.argv[1]))', (source/'zig').read_bytes().hex())
    print(ascii(value))
"""
before, after, support = [str(Path(p).resolve()) for p in sys.argv[1:4]]
env = dict(os.environ, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
for _ in range(3):
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        for case in ('manifest-ascii','manifest-utf8','manifest-invalid','zig-ascii','zig-utf8','zig-invalid'):
            manifest = b'[features]\ndefault = ["ghostty-vt"]\nghostty-vt = []\n'
            if case=='manifest-utf8':
                manifest += '# описание\n'.encode()
            elif case=='manifest-invalid':
                manifest += b'# \xff'
            (base/'Cargo.toml').write_bytes(manifest)
            output = {'zig-ascii': b'version','zig-utf8': '.global_cache_dir = "/build/сборка"'.encode(),'zig-invalid': b'\xff'}.get(case,b'')
            (base/'zig').write_bytes(output)
            def run(folder):
                return subprocess.run([sys.executable,'-B','-c',runner,folder,support,d,case],env=env,capture_output=True,timeout=4)
            old,new = run(before),run(after)
            if case.endswith('-ascii'):
                assert old.returncode==new.returncode==0 and old.stdout==new.stdout
            elif case.endswith('-invalid'):
                assert old.returncode==new.returncode==1 and b'UnicodeDecodeError' in new.stderr
            else:
                expected = b'True\n' if case.startswith('manifest') else (ascii(output.decode('utf-8'))+'\n').encode()
                assert old.returncode==1 and b'UnicodeDecodeError' in old.stderr and new.returncode==0 and new.stdout==expected, (case,old,new)
print("18 paired subprocess cases: ASCII parity, valid UTF-8 accepted, malformed bytes still refused")
