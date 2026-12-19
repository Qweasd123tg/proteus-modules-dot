from pathlib import Path
import hashlib
import json
import os
import resource
import runpy
import shutil
import signal
import subprocess
import sys
import tempfile

root = Path(sys.argv[1])
old = root / 'stock.py'
new = root / 'patched.py'
cfg = runpy.run_path(str(old))
sources, parts = cfg['SOURCES'], cfg['PARTS']
old_pin = Path(sys.argv[2])
assert (old_pin / 'desktop.json').is_file(), old_pin
artifact = tempfile.TemporaryDirectory(prefix="test.", dir=root)
d = Path(artifact.name)
repo = d / 'desktop'
repo.mkdir()

def git(*args):
    return subprocess.check_output(['git', '-C', repo, *args], stderr=subprocess.STDOUT).decode().strip()
git('init','-q')

def populate(big=None, generation='new'):
    for name in sources:
        p = repo / name
        p.parent.mkdir(exist_ok=True,parents=True)
        data = (generation + ':' + name).encode()
        p.write_bytes(data * (500 if name == big else 1))
    for name, (src, sections) in parts.items():
        p = repo / src
        p.parent.mkdir(exist_ok=True,parents=True)
        b = '\n'.join(start + '\n' + generation + '\n' + end + '\n' for start,end in sections)
        p.write_text(b)
    git('add','.')
    git('-c','user.email=fixture@example.invalid','-c','user.name=Fixture','commit','-qm',generation)
    return git('rev-parse','HEAD')

def app(variant, n, initial=True):
    target = d / (variant.stem+str(n))
    scripts = target / 'scripts'
    scripts.mkdir(parents=True)
    shutil.copyfile(variant, scripts / 'sync_desktop.py')
    if initial: shutil.copytree(old_pin, target / 'branding')
    return scripts / 'sync_desktop.py'

def clamp():
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE,(4096,4096))

def run(script, update=False, limited=False, rev=None):
    args = [sys.executable,script]
    if update: args.extend(('--from-desktop',repo))
    if rev: args.extend(('--revision',rev))
    return subprocess.run(args,capture_output=True,preexec_fn=clamp if limited else None)

def bytes_at(script):
    p=script.parent.parent / 'branding'
    return {f.name : f.read_bytes() for f in p.iterdir() if f.is_file()}

checks = 0
for n, big in enumerate((sources[0], sources[3], sources[-1])):
    rev = populate(big, str(n))
    for variant in (old,new):
        a=app(variant,n)
        branded=a.parent.parent/'branding'
        modes={'desktop.json':0o640, 'icon.png':0o660, 'shared.rs':0o664}
        for name,mode in modes.items(): (branded/name).chmod(mode)
        baseline=bytes_at(a)
        assert run(a).returncode==0
        pressure=run(a,True,True,rev)
        assert pressure.returncode and b'File too large' in pressure.stderr, pressure
        snapshot=bytes_at(a)
        if variant == old:
            assert snapshot != baseline
            assert len(snapshot[Path(big).name]) == 4096
            assert run(a).returncode != 0
        else:
            assert snapshot == baseline
            assert run(a).returncode == 0
        assert not list((a.parent.parent/'branding').glob('.desktop.*'))
        clean=run(a,True,rev=rev)
        assert clean.returncode==0, clean
        assert run(a).returncode==0
        pin=json.loads(bytes_at(a)['desktop.json'])
        assert pin['commit'] == rev
        assert len(pin['sha256'])==13
        assert all((branded/name).stat().st_mode & 0o777 == mode for name,mode in modes.items())
        assert all(hashlib.sha256(bytes_at(a)[Path(path).name]).hexdigest() == checksum for path, checksum in pin['sha256'].items())
        checks += 1
    assert bytes_at(d/('stock'+str(n))/'scripts'/'sync_desktop.py') == bytes_at(d/('patched'+str(n))/'scripts'/'sync_desktop.py')
empty=app(new,'empty',False)
assert run(empty,True).returncode == 0
assert run(empty).returncode == 0
print(f'ANDROID_BRANDING_STAGED_REFRESH_PAIRS={checks//2}; success parity on all 13 files; first install, mode preservation, failure cleanup')
