"""Compare exact vendor updater scripts under a real local write limit."""
import hashlib, io, json, pathlib, resource, runpy, shutil, subprocess, sys, tarfile, tempfile
from unittest.mock import patch

digest=lambda b:hashlib.sha256(b).hexdigest()
if len(sys.argv)==3 and sys.argv[2].isdigit():
    script=pathlib.Path(sys.argv[1])
    limit=int(sys.argv[2])
    contents={'source':b'new engine','license':b'L'*8192}
    output=io.BytesIO()
    with tarfile.open(fileobj=output,mode='w:gz') as archive:
        for name,data in contents.items():
            entry=tarfile.TarInfo(name);entry.size=len(data)
            archive.addfile(entry,io.BytesIO(data))
    data=output.getvalue()
    main=runpy.run_path(str(script))['main']
    main.__globals__.update(SHA256=digest(data),FILES={
        'source':('pele.mjs',digest(contents['source'])),
        'license':('LICENSE',digest(contents['license'])),
    })
    resource.setrlimit(resource.RLIMIT_FSIZE,(limit,limit))
    with patch('urllib.request.urlopen',return_value=io.BytesIO(data)):
        main()
    raise SystemExit(0)

for src,fixed in zip(sys.argv[1:],(False,True),strict=True):
    for limit in (1024,65536):
        with tempfile.TemporaryDirectory() as tmp:
            d=pathlib.Path(tmp); root=d/'vendor'/'pele';root.mkdir(parents=True)
            code=d/'update.py';shutil.copyfile(src,code)
            for name in ('pele.mjs','LICENSE'):
                (root/name).write_bytes(b'previous');(root/name).chmod(0o640)
            (d/'patch.json').write_bytes(b'[]')
            (root/'UPSTREAM.json').write_text(json.dumps({
                'local_patch':{'path':'patch.json','sha256':digest(b'[]')},
                'files':{'pele.mjs':{'patched_sha256':digest(b'new engine')}},
            }))
            r=subprocess.run([sys.executable,'-B',__file__,str(code),str(limit)],capture_output=True)
            engine=(root/'pele.mjs').read_bytes(); license=(root/'LICENSE').read_bytes()
            if limit==1024:
                assert r.returncode and b'File too large' in r.stderr,r
                assert (engine,license)==((b'previous',b'previous') if fixed else (b'new engine',b'L'*1024))
            else:
                assert r.returncode==0,r
                assert (engine,license)==(b'new engine',b'L'*8192)
                assert all((root/n).stat().st_mode&0o777==0o640 for n in ('pele.mjs','LICENSE'))
            assert not list(root.glob('.pele-refresh-*'))
print('4 actual write-limit/retry cases, with a synthetic verified archive and real files')
