"""Feed ordinary truncated transfers to POSIX shell and bash with inert commands."""
from pathlib import Path
import subprocess
import sys

old, new = [Path(name).read_bytes() for name in sys.argv[1:3]]
prepare = b'''
mktemp() { printf '%s\\n' '/unused-test-dir'; }
curl() { printf 'download\\n'; return "$FAKE_DOWNLOAD"; }
python3() { printf 'run'; printf ' [%s]' "$@"; printf '\\n'; return "$FAKE_UPDATE"; }
rm() { printf 'cleanup\\n'; }
'''
args = ["--cli","--prefix","/isolated fixture/install","--no-shortcut"]

def run(shell, source, download=0, update=0):
    return subprocess.run([shell, "-s", "--", *args], input=prepare+source,
                          env={"PATH":"/usr/bin:/bin","FAKE_DOWNLOAD":str(download),
                               "FAKE_UPDATE":str(update)}, capture_output=True, timeout=4)

for shell in ["/bin/sh", "/bin/bash"]:
    early = old.rindex(b'install_proteus "$@"')+len(b'install_proteus')
    result = run(shell, old[:early])
    assert result.returncode == 0 and result.stdout == b"download\nrun [/unused-test-dir/install.py]\ncleanup\n"
    complete = new.rindex(b"}")+1
    for i in range(complete):
        result = run(shell, new[:i])
        assert result.stdout == b"", (shell,i,result)
    for download, update in [(0,0),(9,0),(0,13)]:
        before, after = [run(shell, body, download, update) for body in (old,new)]
        assert (before.returncode,before.stdout)==(after.returncode,after.stdout)
        assert after.returncode==(download or update)
        if not download:
            assert b"[--cli] [--prefix] [/isolated fixture/install] [--no-shortcut]" in after.stdout
        else:
            assert after.stdout == b"download\ncleanup\n"
    print(shell, complete, "incomplete prefixes with no effects; full argv/status stay exact")
