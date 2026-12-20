"""Settings export with a fixture that simulates unavailable hard links."""
import contextlib
import errno
import io
import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

before, after = [runpy.run_path(path) for path in sys.argv[1:3]]
for _ in range(3):
    for candidate, impl in enumerate((before, after)):
        for case in ('normal', 'no-links', 'already-created', 'disk-full'):
            with TemporaryDirectory() as tmp:
                root=Path(tmp)
                settings=root/'.config/Proteus-harness/configs'
                settings.mkdir(parents=True)
                profile=b'active_provider = "example"\n'
                (settings/'config.toml').write_bytes(profile)
                archive=root/'settings.tar.gz'
                args=SimpleNamespace(home=root,agent_config=None,desktop_config=None,archive=archive)
                real_link=os.link
                competing=b"existing complete export fixture"
                def commit(staged,dest):
                    if case=='normal':
                        return real_link(staged,dest)
                    if case=='already-created':
                        with dest.open('xb') as stream:
                            stream.write(competing)
                    code=errno.ENOSPC if case=='disk-full' else errno.EOPNOTSUPP
                    raise OSError(code,os.strerror(code),staged)
                caught=None
                with patch.object(os,'link',side_effect=commit):
                    with contextlib.redirect_stdout(io.StringIO()):
                        try:
                            impl['export_archive'](args)
                        except OSError as error:
                            caught=error
                if case=='normal' or (case=='no-links' and candidate):
                    assert caught is None, caught
                    _,files=impl['read_archive'](archive)
                    assert files=={'files/agent/configs/config.toml':profile}
                    assert archive.stat().st_mode & 0o777 == 0o600
                elif case=='already-created':
                    assert archive.read_bytes()==competing
                    assert caught.errno==(errno.EEXIST if candidate else errno.EOPNOTSUPP),caught
                else:
                    assert not archive.exists()
                    assert caught.errno==(errno.ENOSPC if case=='disk-full' else errno.EOPNOTSUPP),caught
                assert not list(root.glob('.settings-*'))
print('12 paired Linux settings exports: supported fallback, archive parity, no overwrite, unexpected errors retained')
