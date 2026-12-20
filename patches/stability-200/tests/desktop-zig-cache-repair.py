"""Exercise exact downloader with real cache publication and local response doubles."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import urllib.request

sys.path.insert(0,sys.argv[3])
original=b"an ordinary managed Zig archive"
digest=sha256(original).hexdigest()
bad=original[:5]

class Interrupted(BytesIO):
    def read(self, *args):
        if self.tell():
            raise OSError("ordinary read failure")
        return super().read(4)

for run in range(3):
    for fixed,path in enumerate(sys.argv[1:3]):
        download=runpy.run_path(path)['download']
        for mode in ('warm','repair','offline','bad-replacement','failed-transfer','missing','unpinned'):
            with TemporaryDirectory() as d:
                p=Path(d)/'zig.tar.xz'
                if mode!='missing':
                    p.write_bytes(original if mode=='warm' else bad)
                    old=p.stat().st_ino
                response=Interrupted(original) if mode=='failed-transfer' else BytesIO(bad if mode=='bad-replacement' else original)
                with patch.object(urllib.request,'urlopen',return_value=response) as fetch:
                    error=None
                    try:
                        actual=download('https://example.invalid/test',p,None if mode=='unpinned' else digest,offline=mode=='offline')
                    except (OSError,RuntimeError) as exc:
                        error=exc
                    if mode in ('offline','bad-replacement','failed-transfer') or (not fixed and mode=='repair'):
                        assert error is not None and p.read_bytes()==bad and p.stat().st_ino==old
                        if mode=='failed-transfer' and fixed:
                            assert isinstance(error,OSError)
                        else:
                            assert 'SHA256 mismatch' in str(error)
                    else:
                        expected=bad if mode=='unpinned' else original
                        assert error is None and actual==sha256(expected).hexdigest() and p.read_bytes()==expected
                        if mode in ('warm','unpinned'):
                            assert p.stat().st_ino==old
                    assert fetch.call_count==int(mode=='missing' or (fixed and mode in ('repair','bad-replacement','failed-transfer')))
                    assert list(Path(d).iterdir())==[p]
print('21 paired exact downloader cases; good warm cache untouched, verified online repair, failed repair preserves old bytes and inode')
