"""Compare release source archives on four committed synthetic repositories."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

COMPONENTS = ("desktop", "harness", "modules", "extensions")
RUN = """
import release, sys
from pathlib import Path
root, output = map(Path, sys.argv[1:])
release.ROOT = root / 'desktop'
release.source_archive({name: root / name for name in ('harness', 'modules', 'extensions')}, output)
"""

def git(root, *args):
    subprocess.run(["git", "-C", root, *args], check=True,
                   env={**os.environ, "GIT_AUTHOR_DATE":"2026-01-02T03:04:05Z",
                        "GIT_COMMITTER_DATE":"2026-01-02T03:04:05Z"})

def records(path):
    with tarfile.open(path) as archive:
        rows = []
        for member in archive:
            data = archive.extractfile(member).read() if member.isfile() else None
            # The staging root and symlinks get fresh creation times in both paths.
            rows.append((member.name, member.type, member.mode, member.linkname, member.size,
                         None if member.name == "sources" or member.issym() else member.mtime,
                         hashlib.sha256(data).hexdigest() if data is not None else None))
        return rows

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    fixture = bytes(range(256)) * 4096
    for name in COMPONENTS:
        repo = root / name
        repo.mkdir()
        git(repo, "init", "-q")
        (repo / "nested").mkdir()
        (repo / "nested/data").write_bytes(fixture + name.encode())
        (repo / "nested/data").chmod(0o755)
        (repo / "link").symlink_to("nested/data")
        (repo / ".gitattributes").write_text("omit export-ignore\nversion export-subst\n")
        (repo / "omit").write_text("committed but excluded")
        (repo / "version").write_text("$Format:%H$\n")
        git(repo, "add", ".")
        git(repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "commit", "-qm", "fixture")
        (repo / "nested/data").write_bytes(b"dirty working tree bytes")
        (repo / "untracked").touch()
    versions = []
    for i, desktop in enumerate(sys.argv[1:]):
        output = root / f"{i}.tar.gz"
        executable = Path(desktop).resolve() / "scripts"
        subprocess.run([sys.executable, "-c", RUN, root, output], cwd=root, check=True,
                       env={**os.environ, "PYTHONPATH":str(executable), "PYTHONDONTWRITEBYTECODE":"1"},
                       timeout=20)
        rows = records(output)
        assert all(Path(row[0]).name not in {"omit", "untracked"} for row in rows)
        assert sum(row[1] == tarfile.SYMTYPE for row in rows) == 4
        versions.append(rows)
    old, new = versions
    assert old == new
    print(f"{len(new)} archive members match by order, type, mode, link, size, committed mtime and content")
