"""Run the actual release command on the repository's inert smoke fixture."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import os
import sys
import tarfile
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "scripts"))
from test_release import ReleaseSourcesTests, release

with patch.dict(os.environ, {"GIT_AUTHOR_DATE":"2022-03-04T00:00:00+00:00",
                             "GIT_COMMITTER_DATE":"2022-03-04T00:00:00+00:00"}):
    case = ReleaseSourcesTests()
    try:
        case.setUp()
        archive, record = case.release_assets_fixture()
        with patch.object(release, "manifest", return_value=record), \
             patch.object(release, "version", wraps=release.version) as version, \
             contextlib.redirect_stdout(io.StringIO()):
            release.assets()
        files = {}
        for path in sorted((archive.parent / "release").iterdir()):
            if path.name.endswith("-sources.tar.gz"):
                with tarfile.open(path) as source:
                    files[path.name] = [
                        (entry.name, entry.mode, entry.type.decode(), entry.size,
                         hashlib.sha256(source.extractfile(entry).read()).hexdigest() if entry.isfile() else None)
                        for entry in source
                    ]
            elif path.name == "SHA256SUMS":
                for line in path.read_text().splitlines():
                    hexdigest, name = line.split("  ", 1)
                    assert hashlib.sha256(path.with_name(name).read_bytes()).hexdigest() == hexdigest
            else:
                files[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        print(json.dumps({"direct_version_reads":version.call_count,"files":files}))
    finally:
        case.doCleanups()
